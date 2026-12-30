"""Общие операции «Слоя» без привязки к веб-фреймворку."""
from __future__ import annotations

import hashlib
import json
import math
import os
import re
import secrets
from functools import lru_cache
from pathlib import Path

import numpy as np

from . import db
from .config import CFG, DATA, ROOT, filament_by_hex, filament_by_id
from .mesh import drop_to_bed, mesh_stats, read_stl, write_3mf, write_stl
from .pricing import color_changes, grams_from_geometry, price
from .sign import PART_NAMES, SignParams, available_fonts, build_sign

PREVIEWS = DATA / "previews"
MODELS = DATA / "models"
UPLOADS = DATA / "uploads"
TOKEN_RE = re.compile(r"^[A-Za-z0-9_\-]{6,40}$")
MATERIALS = ("PLA", "PETG", "TPU", "ABS")
NINJA_BUST = "ninja-bust"
NINJA_BUST_HEIGHT_MM = 150
NINJA_BUST_SOURCE = Path(os.environ.get("SLOY_GALLERY_DIR", ROOT.parent / "Примеры")) / (
    "Meshy_AI_kakashi_bust_3d_20261227_image-to-3d-texture.stl"
)


class InputError(Exception):
    def __init__(self, status, message=""):
        super().__init__(message)
        self.status = status


def check_token(tok: str) -> str:
    if not TOKEN_RE.match(tok or ""):
        raise InputError(404)
    return tok


def palette_hex(fid_or_hex: str) -> str:
    f = filament_by_id(fid_or_hex) or filament_by_hex(fid_or_hex)
    if not f or not f.get("in_stock", True):
        raise InputError(400, "unknown colour")
    return f["hex"]


def stats_quote(stats: dict, scale: float, quantity: int) -> dict:
    """Оценка по сохранённым объёму/площади с учётом масштаба."""
    vol = stats["volume_mm3"] * scale ** 3
    area = stats["area_mm2"] * scale ** 2
    g = grams_from_geometry(vol, area)
    est = price(g, quantity, 0).public()
    est["size_mm"] = [round(s * scale, 1) for s in stats["size_mm"]]
    bed = CFG["printer"]["bed_mm"]
    est["fits_bed"] = all(s <= b for s, b in zip(sorted(est["size_mm"]), sorted(bed)))
    return est


@lru_cache(maxsize=1)
def _ninja_bust_stats(source_mtime: int, source_size: int) -> dict:
    stats = mesh_stats(read_stl(NINJA_BUST_SOURCE.read_bytes()), check=False)
    if not all(math.isfinite(size) and size > 0 for size in stats.size_mm):
        raise InputError(503, "Модель бюста недоступна.")
    return {"size_mm": stats.size_mm, "volume_mm3": stats.volume_mm3, "area_mm2": stats.area_mm2}


def _gallery_length(value) -> float:
    if isinstance(value, bool):
        raise InputError(400, "Введите размеры модели в миллиметрах.")
    try:
        length = float(value)
    except (ValueError, TypeError, OverflowError) as exc:
        raise InputError(400, "Введите размеры модели в миллиметрах.") from exc
    if not math.isfinite(length) or length < 0.1:
        raise InputError(400, "Размеры модели должны быть положительными.")
    return length


@lru_cache(maxsize=8)
def _scaled_ninja_bust_stats(source_mtime: int, source_size: int, ratios: tuple[float, ...]) -> dict:
    tris = read_stl(NINJA_BUST_SOURCE.read_bytes())
    tris *= ratios
    stats = mesh_stats(tris, check=False)
    return {"size_mm": stats.size_mm, "volume_mm3": stats.volume_mm3, "area_mm2": stats.area_mm2}


def gallery_model(height=NINJA_BUST_HEIGHT_MM, quantity=1, dimensions=None) -> dict:
    if dimensions is None:
        height = _gallery_length(height)
    elif not isinstance(dimensions, (list, tuple)) or len(dimensions) != 3:
        raise InputError(400, "Укажите ширину, глубину и высоту модели.")
    else:
        dimensions = [_gallery_length(value) for value in dimensions]
    if not NINJA_BUST_SOURCE.is_file():
        raise InputError(404, "Модель бюста недоступна.")
    source = NINJA_BUST_SOURCE.stat()
    stats = _ninja_bust_stats(source.st_mtime_ns, source.st_size)
    size = stats["size_mm"]
    bed = CFG["printer"]["bed_mm"]
    if dimensions is None:
        ratio = height / size[2]
        fitted = [size[0] * ratio, size[1] * ratio, height]
    else:
        fitted = dimensions
    if fitted[2] > bed[2] or any(axis > limit for axis, limit in zip(sorted(fitted[:2]), sorted(bed[:2]))):
        raise InputError(400, "Модель не помещается на печатный стол.")
    rounded = [round(axis, 1) for axis in fitted]
    if min(rounded) < 0.1:
        raise InputError(400, "Минимальный размер по каждой оси — 0,1 мм.")
    scale = rounded[2] / size[2]
    ratios = (scale,) * 3 if dimensions is None else tuple(axis / original for axis, original in zip(rounded, size))
    if dimensions is None:
        estimate = stats_quote(stats, scale, clamp_qty(quantity))
    else:
        scaled = _scaled_ninja_bust_stats(source.st_mtime_ns, source.st_size, ratios)
        estimate = stats_quote(scaled, 1, clamp_qty(quantity))
    return {"id": NINJA_BUST, "height_mm": rounded[2], "source_size_mm": size,
            "bed_mm": bed, "scale": scale, "scale_xyz": ratios, "estimate": estimate}


def clamp_qty(v) -> int:
    try:
        return int(min(max(int(v), 1), 500))
    except (TypeError, ValueError):
        return 1


def _sign_from_request(data: dict) -> SignParams:
    raw = data.get("params") or {}
    colors_in = raw.get("colors") or {}
    colors = {}
    for part in ("base", "text", "text2", "border"):
        if colors_in.get(part):
            colors[part] = palette_hex(colors_in[part])
    raw = {**raw, "colors": colors}
    p = SignParams.from_dict(raw)
    fonts = available_fonts()
    if p.font not in fonts and fonts:
        p.font = next(iter(fonts))
    return p


def _sign_estimate(result, quantity: int) -> dict:
    grams = 0.0
    for b in result.bodies:
        st = mesh_stats(b.tris, check=False)
        grams += grams_from_geometry(st.volume_mm3, st.area_mm2)
    ch = color_changes([(b.color, b.zlo, b.zhi) for b in result.bodies])
    est = price(grams, quantity, ch).public()
    est["size_mm"] = [round(s, 1) for s in result.size_mm]
    return est


def _sign_preview(data: dict) -> dict:
    p = _sign_from_request(data)
    qty = clamp_qty(data.get("quantity", 1))
    geo = {k: v for k, v in p.__dict__.items() if k != "colors"}      # цвета не меняют форму
    key = hashlib.sha1(json.dumps(geo, sort_keys=True, ensure_ascii=False).encode()).hexdigest()[:16]
    meta_path = PREVIEWS / f"{key}.json"
    if meta_path.exists():
        meta = json.loads(meta_path.read_text(encoding="utf-8"))
    else:
        try:
            res = build_sign(p, px=0.5)
        except ValueError as e:
            return {"error": str(e), "warnings": [str(e)]}
        bodies, grams = [], 0.0
        for i, b in enumerate(res.bodies):
            name = f"{key}_{i}.stl"
            (PREVIEWS / name).write_bytes(write_stl(b.tris))
            st = mesh_stats(b.tris, check=False)
            grams += grams_from_geometry(st.volume_mm3, st.area_mm2)
            bodies.append({"url": f"/files/preview/{name}", "part": b.part, "zlo": b.zlo, "zhi": b.zhi})
        meta = {"bodies": bodies, "warnings": res.warnings, "grams": grams,
                "size_mm": [round(s, 1) for s in res.size_mm]}
        meta_path.write_text(json.dumps(meta), encoding="utf-8")
    for b in meta["bodies"]:
        b["color"] = p.colors.get(b["part"]) or p.colors.get("text") or "#FFFFFF"
    ch = color_changes([(b["color"], b["zlo"], b["zhi"]) for b in meta["bodies"]])
    est = price(meta["grams"], qty, ch).public()
    est["size_mm"] = meta["size_mm"]
    return {"bodies": [{"url": b["url"], "color": b["color"], "part": b["part"]} for b in meta["bodies"]],
            "warnings": meta["warnings"], "estimate": est}


def _ingest_stl(raw: bytes, filename: str) -> dict:
    tris = read_stl(raw)
    if len(tris) == 0 or not np.isfinite(tris).all():
        raise ValueError("empty")
    tris = drop_to_bed(tris)
    st = mesh_stats(tris)
    name = f"{secrets.token_hex(8)}.stl"
    path = UPLOADS / name
    path.write_bytes(write_stl(tris))
    stats = {"volume_mm3": st.volume_mm3, "area_mm2": st.area_mm2, "size_mm": list(st.size_mm),
             "watertight": st.consistent, "triangles": st.triangles}
    up = db.create_upload(filename[:120], str(path), stats)
    return {"token": up["token"], "url": f"/upload/{up['token']}"}


def _prepare_order(data: dict) -> tuple[str, dict, int, dict, list[tuple[str, bytes]]]:
    """Проверяет заказ, заново считает цену на сервере и готовит файлы для печати."""
    kind = data.get("kind")
    material = data.get("material", "PLA")
    if material not in MATERIALS:
        raise InputError(400, "Выберите PLA, PETG, TPU или ABS.")
    qty = clamp_qty(data.get("quantity", 1))
    files: list[tuple[str, bytes]] = []
    if kind == "sign":
        p = _sign_from_request(data)
        res = build_sign(p, px=0.25)
        # цену берём ту же, что клиент видел в превью (там сетка грубее, граммы чуть другие)
        est = _sign_preview({"params": data.get("params") or {}, "quantity": qty}).get("estimate") \
            or _sign_estimate(res, qty)
        bodies3mf = []
        for b in res.bodies:
            fil = filament_by_hex(b.color)
            cname = fil["ru"] if fil else b.color
            bodies3mf.append((f"{PART_NAMES[b.part][0]} — {cname}", b.color, b.tris))
        files.append(("model.3mf", write_3mf(bodies3mf)))
        files.append(("model.stl", write_stl(np.concatenate([b.tris for b in res.bodies]))))
        params = {"sign": {k: v for k, v in p.__dict__.items()},
                  "colors_named": {b.part: (filament_by_hex(b.color) or {}).get("ru", b.color)
                                   for b in res.bodies}}
    elif kind == "figurine":
        token = check_token(str(data.get("job", "")))
        job = db.get_job(token)
        if not job or job["status"] != "done":
            raise InputError(400, "model not ready")
        h = float(np.clip(float(data.get("height_mm") or CFG["figurine"]["default_height_mm"]), 20, 200))
        color = palette_hex(str(data.get("color", "")))
        st = job["stats"]
        scale = h / st.get("ref_mm", st["size_mm"][2])
        est = stats_quote(st, scale, qty)
        tris = read_stl(Path(job["result"]).read_bytes()) * scale
        files.append(("model.stl", write_stl(drop_to_bed(tris))))
        files.append(("photo.png", Path(job["photo"]).read_bytes()))
        params = {"job": token, "height_mm": h, "color": color,
                  "color_name": (filament_by_hex(color) or {}).get("ru", color)}
    elif kind == "gallery":
        if data.get("model") != NINJA_BUST:
            raise InputError(404, "Модель бюста недоступна.")
        model = gallery_model(data.get("height_mm"), qty, data.get("size_mm"))
        est = model["estimate"]
        tris = read_stl(NINJA_BUST_SOURCE.read_bytes())
        tris *= model["scale_xyz"]
        files.append(("model.stl", write_stl(drop_to_bed(tris))))
        params = {"model": model["id"], "height_mm": model["height_mm"], "size_mm": est["size_mm"]}
    elif kind == "upload":
        token = check_token(str(data.get("upload", "")))
        up = db.get_upload(token)
        if not up:
            raise InputError(400, "unknown upload")
        scale = float(np.clip(float(data.get("scale") or 100), 10, 1000)) / 100
        color = palette_hex(str(data.get("color", "")))
        est = stats_quote(up["stats"], scale, qty)
        tris = read_stl(Path(up["path"]).read_bytes()) * scale
        files.append(("model.stl", write_stl(drop_to_bed(tris))))
        params = {"upload": token, "filename": up["filename"], "scale_pct": round(scale * 100),
                  "color": color, "color_name": (filament_by_hex(color) or {}).get("ru", color),
                  "watertight": up["stats"].get("watertight")}
    else:
        raise InputError(400, "unknown kind")
    params["material"] = material
    return kind, params, qty, est, files


def _clean(s, n=200) -> str:
    return str(s or "").strip()[:n]


