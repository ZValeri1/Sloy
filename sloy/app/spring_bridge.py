"""Локальный протокол JSON Lines для Spring. HTTP-сервер здесь не запускается."""
from __future__ import annotations

import base64
import contextlib
import json
import os
import re
import secrets
import sys
import traceback
from pathlib import Path
from types import SimpleNamespace

from jinja2 import Environment, FileSystemLoader, select_autoescape
from PIL import Image

from . import db
from .config import CFG
from .i18n import js_strings, t
from .operations import (MATERIALS, MODELS, NINJA_BUST_HEIGHT_MM, NINJA_BUST_SOURCE, PREVIEWS, UPLOADS,
                         InputError, _clean, _ingest_stl, _prepare_order, _sign_preview, check_token,
                         clamp_qty, gallery_model, stats_quote)
from .sign import available_fonts
from worker.generators.relief import Generator
from worker.worker import process as generate_photo

templates = Environment(loader=FileSystemLoader(Path(__file__).parent / "templates"),
                        autoescape=select_autoescape(("html",)))


def render(name, lang, path, **context):
    return templates.get_template(name + ".html").render(
        request=SimpleNamespace(url=SimpleNamespace(path=path)), lang=lang, cfg=CFG,
        t=lambda key, **kw: t(key, lang, **kw),
        site_name=CFG["site"]["name_en" if lang == "en" else "name"],
        integrated=True, material_picker=os.environ.get("SLOY_MATERIAL_PICKER") == "1",
        print_table=os.environ.get("SLOY_PRINT_TABLE") == "1",
        studio_theme=os.environ.get("SLOY_STUDIO_THEME") == "1",
        materials=MATERIALS, filaments=[f for f in CFG["filaments"] if f.get("in_stock", True)],
        **context)


def page(name, lang, path, token="", fresh=False):
    context = {}
    if name in ("index", "gallery_order"):
        context.update(ninja_bust_available=NINJA_BUST_SOURCE.is_file(), bust_height=NINJA_BUST_HEIGHT_MM)
    if name == "gallery_order" and not context["ninja_bust_available"]:
        return {"status": 404, "html": render("notfound", lang, path)}
    if name == "sign":
        strings = js_strings(lang, ["warn_thin_strokes", "warn_too_big", "warn_empty_text",
                                    "updating", "per_piece", "colors_hint"])
        strings["colors_hint"] = t("colors_hint", lang, n=CFG["max_colors"])
        context.update(fonts=[{"id": k, "label": v[lang]} for k, v in available_fonts().items()],
                       js_strings=strings)
    if name == "upload":
        if token and not db.get_upload(check_token(token)):
            return {"status": 404, "html": render("notfound", lang, path)}
        context.update(upload_token=token, js_strings=js_strings(
            lang, ["upload_not_watertight", "upload_too_big", "per_piece"]))
    if name == "photo":
        if token and not db.get_job(check_token(token)):
            return {"status": 404, "html": render("notfound", lang, path)}
        context.update(job_token=token, heights=CFG["figurine"]["heights_mm"],
                       default_h=CFG["figurine"]["default_height_mm"],
                       js_strings=js_strings(lang, ["photo_queued", "photo_running", "photo_failed",
                                                    "photo_done", "per_piece", "upload_too_big"]))
    if name == "order":
        order = db.get_order(check_token(token))
        if not order:
            return {"status": 404, "html": render("notfound", lang, path)}
        context.update(order=order, statuses=db.ORDER_STATUSES, fresh=fresh)
    return {"status": 200, "html": render(name, lang, path, **context)}


def ingest(kind, staged, filename):
    if kind == "upload":
        try:
            return _ingest_stl(Path(staged).read_bytes(), filename)
        except ValueError as exc:
            raise InputError(400, "not_stl") from exc
    if Path(staged).stat().st_size > CFG["figurine"]["max_photo_mb"] * 1024 * 1024:
        raise InputError(413, "Фото превышает допустимый размер.")
    photo = UPLOADS / f"{secrets.token_hex(8)}.png"
    try:
        with Image.open(staged) as image:
            if image.width * image.height > 16_000_000:
                raise ValueError("Размер фото превышает 16 Мп.")
            image.thumbnail((1024, 1024))
            image.convert("RGBA" if image.mode in ("RGBA", "LA", "P") else "RGB").save(photo)
    except (OSError, ValueError, Image.DecompressionBombError) as exc:
        photo.unlink(missing_ok=True)
        raise InputError(400, "Не удалось открыть фото. Максимальный размер — 16 Мп.") from exc
    job = db.create_job(str(photo))
    return {"token": job["token"], "url": f"/photo/{job['token']}"}


def generate(token):
    job = db.claim_next_job(check_token(token))
    if job:
        try:
            generate_photo(Generator(), job)
        except Exception as exc:
            db.finish_job(job["id"], None, None, str(exc)[:500])


def estimate(kind, token, size, quantity):
    token = check_token(token)
    job = db.get_upload(token) if kind == "upload" else db.get_job(token)
    if not job:
        raise InputError(404, "Модель не найдена.")
    qty = clamp_qty(quantity)
    if kind == "upload":
        return {"model_url": f"/files/upload/{token}.stl", "filename": job["filename"],
                "watertight": job["stats"].get("watertight", False),
                "estimate": stats_quote(job["stats"], max(10, min(size or 100, 1000)) / 100, qty)}
    data = {"status": job["status"], "position": db.queue_position(token)}
    if job["status"] == "failed":
        data["error"] = (job.get("error") or "")[:200]
    if job["status"] == "done" and job.get("stats"):
        stats = job["stats"]
        scale = max(20, min(size or CFG["figurine"]["default_height_mm"], 200)) / stats.get(
            "ref_mm", stats["size_mm"][2])
        data.update(estimate=stats_quote(stats, scale, qty), model_url=f"/files/job/{token}.stl",
                    watertight=stats.get("watertight", False))
    return data


def file(kind, name):
    if kind == "preview" and re.fullmatch(r"[0-9a-f]{16}_\d+\.stl", name):
        path = PREVIEWS / name
    elif kind in ("upload", "job") and name.endswith(".stl"):
        token = check_token(name[:-4])
        record = db.get_upload(token) if kind == "upload" else db.get_job(token)
        key = "path" if kind == "upload" else "result"
        path = Path(record[key]) if record and record.get(key) else None
    else:
        path = None
    if not path or not path.is_file():
        raise InputError(404, "Файл не найден.")
    return {"path": str(path.resolve())}


def order(data, lang):
    raw = data.get("contact") or {}
    if not isinstance(raw, dict):
        raise InputError(400, t("err_contact", lang))
    contact = {k: _clean(raw.get(k), 500 if k == "comment" else 200) for k in
               ("name", "phone", "email", "telegram", "delivery_service", "delivery_city",
                "delivery_point", "comment")}
    if not (contact["phone"] or contact["email"]) or (
            contact["email"] and not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", contact["email"])):
        raise InputError(400, t("err_contact", lang))
    if raw.get("consent") is not True:
        raise InputError(400, t("err_consent", lang))
    if contact["delivery_service"] not in {s["id"] for s in CFG["delivery"]["services"]}:
        contact["delivery_service"] = "pickup"
    kind, params, qty, price, files = _prepare_order(data)
    with db.conn():
        stored = db.create_order(kind, params, qty, price, contact, lang, commit=False)
        folder = order_folder(stored)
        folder.mkdir(parents=True, exist_ok=True)
        for name, blob in files:
            (folder / name).write_bytes(blob)
        (folder / "order.json").write_text(json.dumps(stored, ensure_ascii=False, indent=2), encoding="utf-8")
    return {"token": stored["token"], "url": f"/o/{stored['token']}?new=1"}


def order_folder(order):
    return MODELS / f"{order['id']:05d}_{order['token']}"


def admin(action, auth, oid=0, status="", name="", fields=None):
    settings = CFG["admin"]
    if not settings.get("password"):
        raise InputError(403, "Задайте admin.password в settings.json и перезапустите сервер.")
    try:
        login = base64.b64decode(auth[6:], validate=True).partition(b":") if auth.startswith("Basic ") else None
    except ValueError:
        login = None
    if not (login and secrets.compare_digest(login[0], settings["user"].encode())
            and secrets.compare_digest(login[2], settings["password"].encode())):
        raise InputError(401, "Требуется авторизация.")
    if action == "list":
        orders = db.list_orders(status if status in db.ORDER_STATUSES else None)
        return {"html": render("admin", "ru", "/admin", orders=orders, jobs=db.list_jobs(20),
                               statuses=db.ORDER_STATUSES, cur_status=status)}
    order = db.get_order_by_id(oid)
    if not order:
        raise InputError(404, "Заказ не найден.")
    folder = order_folder(order)
    if action == "file":
        path = folder / name
        if name not in ("model.stl", "model.3mf", "photo.png", "order.json") or not path.is_file():
            raise InputError(404, "Файл не найден.")
        return {"path": str(path.resolve())}
    if action == "update":
        state = fields.get("status")
        db.update_order(oid, status=state if state in db.ORDER_STATUSES else order["status"],
                        final_price=float(fields["final_price"]) if fields.get("final_price") else None,
                        admin_note=_clean(fields.get("admin_note"), 2000))
        return {}
    cost = order["estimate"]
    material = (cost["grams"] + cost.get("purge_g", 0)) * order["quantity"] * CFG["pricing"]["material_cost_per_g"]
    price = order.get("final_price") or cost["total"]
    return {"html": render("admin_order", "ru", f"/admin/o/{oid}", order=order,
                           files=sorted(p.name for p in folder.iterdir()) if folder.exists() else [],
                           statuses=db.ORDER_STATUSES, margin={"material": round(material), "price": price})}


OPERATIONS = {"page": page, "ingest": ingest, "generate": generate, "estimate": estimate,
              "file": file, "order": order, "gallery_model": gallery_model,
              "preview": _sign_preview, "admin": admin, "ping": lambda: {}}


if __name__ == "__main__":
    for line in sys.stdin:
        try:
            request = json.loads(line)
            with contextlib.redirect_stdout(sys.stderr):
                result = OPERATIONS[request["op"]](**request.get("args", {}))
            response = {"result": result}
        except InputError as exc:
            response = {"status": exc.status, "error": str(exc)}
        except (ValueError, TypeError, KeyError):
            response = {"status": 400, "error": "Проверьте параметры запроса."}
        except Exception:
            traceback.print_exc(file=sys.stderr)
            response = {"status": 500, "error": "Не удалось обработать запрос."}
        print(json.dumps(response, ensure_ascii=False, allow_nan=False), flush=True)
