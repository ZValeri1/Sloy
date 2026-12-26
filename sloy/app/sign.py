"""Конструктор: таблички и брелоки с надписью, до 4 цветов.

Надпись растеризуется шрифтом в карту пикселей, затем каждая часть (основа,
надпись, вторая строка, рамка) превращается в отдельное замкнутое тело.
В 3MF тела лежат отдельными объектами — в слайсере каждому назначается
свой пруток (AD5X печатает до 4 цветов).
"""
from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont
from scipy import ndimage

from .heightmap import columns_to_mesh, fix_diagonals

S8 = np.ones((3, 3), bool)

# ---------------------------------------------------------------- шрифты

_FONT_CANDIDATES = {
    "bold": ("Жирный", "Bold", [
        "arialbd.ttf", "DejaVuSans-Bold.ttf", "LiberationSans-Bold.ttf", "Arial Bold.ttf"]),
    "narrow": ("Узкий", "Narrow", [
        "ARIALNB.TTF", "arialnb.ttf", "DejaVuSansCondensed-Bold.ttf", "LiberationSansNarrow-Bold.ttf"]),
    "serif": ("С засечками", "Serif", [
        "georgiab.ttf", "timesbd.ttf", "DejaVuSerif-Bold.ttf", "LiberationSerif-Bold.ttf"]),
    "mono": ("Моноширинный", "Mono", [
        "consolab.ttf", "courbd.ttf", "DejaVuSansMono-Bold.ttf", "LiberationMono-Bold.ttf"]),
}

_FONT_DIRS = [
    Path(__file__).parent / "fonts",
    Path(os.environ.get("WINDIR", "C:/Windows")) / "Fonts",
    Path.home() / "AppData/Local/Microsoft/Windows/Fonts",
    Path("/usr/share/fonts"),
    Path("/usr/local/share/fonts"),
    Path("/Library/Fonts"),
    Path("/System/Library/Fonts/Supplemental"),
]


def _find_file(name: str) -> Path | None:
    low = name.lower()
    for d in _FONT_DIRS:
        if not d.exists():
            continue
        direct = d / name
        if direct.exists():
            return direct
        for p in d.rglob("*"):
            if p.name.lower() == low:
                return p
    return None


_font_cache: dict[str, dict] | None = None


def available_fonts() -> dict[str, dict]:
    """{ключ: {"ru": подпись, "en": подпись, "path": путь}} — только найденные.
    Свои шрифты .ttf/.otf можно положить в app/fonts/ — они появятся в списке."""
    global _font_cache
    if _font_cache is not None:
        return _font_cache
    found: dict[str, dict] = {}
    for key, (ru, en, files) in _FONT_CANDIDATES.items():
        for f in files:
            p = _find_file(f)
            if p:
                found[key] = {"ru": ru, "en": en, "path": str(p)}
                break
    user_dir = Path(__file__).parent / "fonts"
    if user_dir.exists():
        for p in sorted(user_dir.glob("*.[ot]tf")):
            found["user_" + p.stem] = {"ru": p.stem, "en": p.stem, "path": str(p)}
    _font_cache = found
    return found


# ---------------------------------------------------------------- параметры

@dataclass
class SignParams:
    kind: str = "keychain"            # keychain | sign
    line1: str = "Аня"
    line2: str = ""
    font: str = "bold"
    letter_mm: float = 7.0            # высота заглавной буквы
    shape: str = "rounded"            # rounded | rect | pill
    style: str = "raised"             # raised | flush
    base_mm: float = 2.4
    relief_mm: float = 1.0
    border_mm: float = 0.0
    padding_mm: float = 3.0
    colors: dict = field(default_factory=lambda: {
        "base": "#FFFFFF", "text": "#1E2430", "text2": "#2F5BEA", "border": "#2F5BEA"})

    @classmethod
    def from_dict(cls, d: dict) -> "SignParams":
        p = cls()
        for k in ("kind", "line1", "line2", "font", "shape", "style"):
            if k in d and d[k] is not None:
                setattr(p, k, str(d[k]))
        for k in ("letter_mm", "base_mm", "relief_mm", "border_mm", "padding_mm"):
            if k in d and d[k] not in (None, ""):
                setattr(p, k, float(d[k]))
        if isinstance(d.get("colors"), dict):
            p.colors.update({k: v for k, v in d["colors"].items() if v})
        return p.clamp()

    def clamp(self) -> "SignParams":
        self.kind = self.kind if self.kind in ("keychain", "sign") else "keychain"
        self.shape = self.shape if self.shape in ("rounded", "rect", "pill") else "rounded"
        self.style = self.style if self.style in ("raised", "flush") else "raised"
        self.line1 = (self.line1 or "").strip()[:40]
        self.line2 = (self.line2 or "").strip()[:40]
        self.letter_mm = float(np.clip(self.letter_mm, 4.0, 40.0))
        self.base_mm = float(np.clip(self.base_mm, 1.2, 6.0))
        self.relief_mm = float(np.clip(self.relief_mm, 0.6, 3.0))
        self.border_mm = float(np.clip(self.border_mm, 0.0, 5.0))
        if 0 < self.border_mm < 1.2:
            self.border_mm = 1.2          # тоньше 3 линий сопла 0.4 не напечатается
        self.padding_mm = float(np.clip(self.padding_mm, 1.5, 15.0))
        return self


@dataclass
class Body:
    name: str          # основа / надпись / ...
    part: str          # base | text | text2 | border
    color: str
    tris: np.ndarray
    zlo: float
    zhi: float


@dataclass
class SignResult:
    bodies: list[Body]
    size_mm: tuple[float, float, float]
    warnings: list[str]


PART_NAMES = {"base": ("Основа", "Base"), "text": ("Надпись", "Text"),
              "text2": ("Вторая строка", "Second line"), "border": ("Рамка", "Border")}


# ---------------------------------------------------------------- растеризация

def _render_line(text: str, font_path: str, letter_mm: float, px: float) -> np.ndarray:
    probe = ImageFont.truetype(font_path, 200)
    l, t, r, b = probe.getbbox("Н")
    cap_px_at_200 = max(b - t, 1)
    size = max(4, int(round(200 * (letter_mm / px) / cap_px_at_200)))
    font = ImageFont.truetype(font_path, size)
    l, t, r, b = font.getbbox(text)
    w, h = max(r - l, 1) + 4, max(b - t, 1) + 4
    img = Image.new("L", (w, h), 0)
    ImageDraw.Draw(img).text((2 - l, 2 - t), text, fill=255, font=font)
    return np.array(img) >= 128


def _disk(r_px: float) -> np.ndarray:
    r = int(np.ceil(r_px))
    y, x = np.mgrid[-r:r + 1, -r:r + 1]
    return x * x + y * y <= r_px * r_px + 1e-9


def _rounded_rect(H, W, x0, y0, x1, y1, rad, px):
    """Маска скруглённого прямоугольника в мм-координатах центров пикселей."""
    yy, xx = (np.mgrid[0:H, 0:W] + 0.5) * px
    cx = np.clip(xx, x0 + rad, x1 - rad)
    cy = np.clip(yy, y0 + rad, y1 - rad)
    return (xx - cx) ** 2 + (yy - cy) ** 2 <= rad * rad + 1e-9


# ---------------------------------------------------------------- генерация

def build_sign(p: SignParams, px: float = 0.25) -> SignResult:
    warnings: list[str] = []
    fonts = available_fonts()
    if not fonts:
        raise RuntimeError("Не найдено ни одного шрифта. Положите .ttf в app/fonts/")
    font = fonts.get(p.font) or next(iter(fonts.values()))
    lines = [s for s in (p.line1, p.line2) if s]
    if not lines:
        lines = ["?"]
        warnings.append("empty_text")

    masks = [_render_line(s, font["path"], p.letter_mm if i == 0 else p.letter_mm * 0.75, px)
             for i, s in enumerate(lines)]
    gap_px = int(round(0.45 * p.letter_mm / px))
    text_w = max(m.shape[1] for m in masks)
    text_h = sum(m.shape[0] for m in masks) + gap_px * (len(masks) - 1)

    frame = p.border_mm + p.padding_mm
    plate_w = text_w * px + 2 * frame
    plate_h = text_h * px + 2 * frame
    side_extra = 0.0
    if p.shape == "pill":                 # скругления не должны резать буквы
        side_extra = plate_h * 0.3
        plate_w += 2 * side_extra
    ring_r = hole_r = 0.0
    left_extra = 0.0
    if p.kind == "keychain":
        hole_r = 2.4
        ring_r = hole_r + max(2.4, p.border_mm + 1.6)
        left_extra = ring_r + 1.0
        plate_h = max(plate_h, 2 * ring_r + 1.0)
    if plate_w + left_extra > 200 or plate_h > 200:
        warnings.append("too_big")

    margin = 1.0
    W = int(np.ceil((plate_w + left_extra + 2 * margin) / px))
    H = int(np.ceil((plate_h + 2 * margin) / px))
    if W * H > 2_500_000:
        raise ValueError("too_big")

    x0, y0 = margin + left_extra, margin
    x1, y1 = x0 + plate_w, y0 + plate_h
    if p.shape == "pill":
        rad = plate_h / 2
    elif p.shape == "rounded":
        rad = min(3.0, plate_h / 3)
    else:
        rad = 0.6
    plate = _rounded_rect(H, W, x0, y0, x1, y1, rad, px)

    if p.kind == "keychain":
        yy, xx = (np.mgrid[0:H, 0:W] + 0.5) * px
        hcx = x0 - left_extra + ring_r + 0.2
        hcy = (y0 + y1) / 2
        d2 = (xx - hcx) ** 2 + (yy - hcy) ** 2
        plate |= d2 <= ring_r ** 2
        # перемычка между кольцом и пластиной
        plate |= (xx >= hcx) & (xx <= x0 + rad + 0.1) & (np.abs(yy - hcy) <= ring_r)
        plate &= d2 > hole_r ** 2
    plate = fix_diagonals(plate)

    # текст
    text_parts = []
    ty = int(round((y0 + frame) / px))
    for i, m in enumerate(masks):
        full = np.zeros((H, W), bool)
        tx = int(round((x0 + frame + side_extra) / px + (text_w - m.shape[1]) / 2))
        hh, ww = m.shape
        full[ty:ty + hh, tx:tx + ww] = m[: H - ty, : W - tx]
        text_parts.append(full)
        ty += hh + gap_px

    border_px = p.border_mm / px
    if border_px > 0:
        core = fix_diagonals(ndimage.binary_erosion(plate, _disk(border_px))) & plate
        border = plate & ~core
    else:
        core = plate
        border = np.zeros_like(plate)
    safe = ndimage.binary_erosion(core, S8, iterations=2)
    text_parts = [fix_diagonals(t & safe) & safe for t in text_parts]
    text_parts = [fix_diagonals(t) for t in text_parts]
    border = fix_diagonals(border) & plate

    hb, ht = p.base_mm, p.relief_mm
    zeros = np.zeros((H, W))
    raised_parts = [("text", text_parts[0])]
    if len(text_parts) > 1:
        raised_parts.append(("text2", text_parts[1]))
    if border.any():
        raised_parts.append(("border", border))

    bodies: list[Body] = []
    if p.style == "raised":
        base_lo, base_hi = zeros, np.where(plate, hb, 0.0)
        part_lo, part_hi = hb, hb + ht
    else:
        lowered = np.zeros_like(plate)
        for _, m in raised_parts:
            lowered |= m
        # верхний уровень основы не должен касаться себя по диагонали
        for _ in range(10):
            upper = fix_diagonals(plate & ~lowered) & plate
            new_low = plate & ~upper
            raised_parts = [(k, fix_diagonals(m & new_low) & new_low) for k, m in raised_parts]
            lowered2 = np.zeros_like(plate)
            for _, m in raised_parts:
                lowered2 |= m
            if np.array_equal(lowered2, lowered):
                break
            lowered = lowered2
        base_lo = zeros
        base_hi = np.where(plate, np.where(lowered, hb - ht, hb), 0.0)
        part_lo, part_hi = hb - ht, hb

    def mk(part, lo, hi, zlo, zhi):
        tris = columns_to_mesh(lo, hi, px)
        if len(tris) == 0:
            return
        color = p.colors.get(part) or p.colors.get("text") or "#FFFFFF"
        ru, _ = PART_NAMES[part]
        bodies.append(Body(ru, part, color, tris, zlo, zhi))

    mk("base", base_lo, base_hi, 0.0, hb)
    for part, m in raised_parts:
        if m.any():
            mk(part, np.where(m, part_lo, 0.0), np.where(m, part_hi, 0.0), part_lo, part_hi)

    # общий центр и низ на столе
    allv = np.concatenate([b.tris.reshape(-1, 3) for b in bodies])
    lo, hi = allv.min(0), allv.max(0)
    shift = np.array([-(lo[0] + hi[0]) / 2, -(lo[1] + hi[1]) / 2, -lo[2]])
    for b in bodies:
        b.tris = b.tris + shift
    fine = [_render_line(s, font["path"], p.letter_mm if i == 0 else p.letter_mm * 0.75, 0.1)
            for i, s in enumerate(lines)]
    if _thin_strokes(fine, 0.1):
        warnings.append("thin_strokes")
    return SignResult(bodies, tuple((hi - lo).tolist()), warnings)


def _thin_strokes(parts: list[np.ndarray], px: float, min_mm: float = 0.8) -> bool:
    """Есть ли штрихи тоньше min_mm (сопло 0.4 мм их почти не пропечатает)."""
    k = max(1, int(round(min_mm / px / 2)))   # проверка на мелкой сетке 0.1 мм
    for m in parts:
        if not m.any():
            continue
        opened = ndimage.binary_opening(m, S8, iterations=k)
        if opened.sum() < 0.6 * m.sum():
            return True
    return False


def distinct_colors(result: SignResult) -> list[str]:
    seen = []
    for b in result.bodies:
        c = b.color.upper()
        if c not in seen:
            seen.append(c)
    return seen
