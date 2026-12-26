"""Генератор без нейросети: объёмный «барельеф» по силуэту с фото.

Фон отделяется по цвету краёв кадра (или по прозрачности PNG), силуэт
«надувается» по расстоянию до края. Получается фигурка-плашка (магнит,
значок, брелок). Работает на любом компьютере без видеокарты — годится,
чтобы проверить весь путь заказа до установки настоящей модели."""
from __future__ import annotations

import numpy as np
from PIL import Image
from scipy import ndimage

from app.heightmap import columns_to_mesh, fix_diagonals


class Generator:
    name = "relief"
    size_axis = "max"       # клиент выбирает длину длинной стороны, а не высоту

    def __init__(self, long_side_px: int = 200, base: float = 0.12, puff: float = 0.35):
        self.n = long_side_px
        self.base = base        # толщина плоской части, в долях от высоты силуэта... в «пикселях» сетки
        self.puff = puff

    def _mask(self, img: Image.Image) -> np.ndarray:
        if img.mode == "RGBA":
            a = np.array(img)[:, :, 3]
            if (a < 128).mean() > 0.05:
                return a >= 128
        rgb = np.asarray(img.convert("RGB")).astype(np.float32)
        border = np.concatenate([rgb[0], rgb[-1], rgb[:, 0], rgb[:, -1]])
        bg = np.median(border, axis=0)
        dist = np.linalg.norm(rgb - bg, axis=2)
        thr = max(30.0, np.percentile(np.linalg.norm(border - bg, axis=1), 95) * 1.5)
        m = dist > thr
        m = ndimage.binary_opening(m, iterations=2)
        m = ndimage.binary_fill_holes(m)
        lab, n = ndimage.label(m)
        if n == 0:
            raise ValueError("на фото не найден предмет — попробуйте фото на однотонном фоне")
        sizes = ndimage.sum(m, lab, range(1, n + 1))
        return lab == (int(np.argmax(sizes)) + 1)

    def generate(self, photo_path: str) -> np.ndarray:
        img = Image.open(photo_path)
        img.thumbnail((self.n, self.n))
        m = self._mask(img)
        if m.mean() < 0.01:
            raise ValueError("предмет на фото слишком маленький")
        m = np.pad(m, 2)
        m = ndimage.binary_closing(m, iterations=2)
        m = fix_diagonals(ndimage.binary_fill_holes(m))
        d = ndimage.distance_transform_edt(m)
        h_px = m.shape[0]
        thick = self.base * h_px * 0.25
        dome = np.sqrt(np.clip(d / max(d.max(), 1), 0, 1)) * self.puff * h_px * 0.25
        hi = np.where(m, np.round((thick + dome) * 4) / 4, 0.0)   # ступеньки, как слои
        lo = np.zeros_like(hi)
        # ступенчатые уровни тоже не должны касаться друг друга по диагонали
        for level in np.unique(hi[hi > 0]):
            mk = hi >= level
            fixed = fix_diagonals(mk) & m
            hi[fixed & ~mk] = level
        return columns_to_mesh(lo, hi, 1.0)
