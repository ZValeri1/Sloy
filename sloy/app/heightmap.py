"""Превращает «карту столбиков» в замкнутую (водонепроницаемую) сетку.

Каждый пиксель маски — вертикальный столбик от zlo до zhi. Соседние столбики
соединяются стенками; стенки делятся по всем высотам в общем углу, поэтому
у сетки нет T-стыков и каждое ребро принадлежит ровно двум граням.
"""
from __future__ import annotations

import numpy as np


def fix_diagonals(mask: np.ndarray, max_iter: int = 50) -> np.ndarray:
    """Убирает касания пикселей только по диагонали (шахматный квадрат 2x2):
    в таких местах ребро сетки было бы у четырёх граней. Дозаполняет пиксель."""
    m = mask.copy()
    for _ in range(max_iter):
        a, b = m[:-1, :-1], m[:-1, 1:]
        c, d = m[1:, :-1], m[1:, 1:]
        p1 = a & d & ~b & ~c
        p2 = b & c & ~a & ~d
        if not (p1.any() or p2.any()):
            break
        i, j = np.nonzero(p1)
        m[i, j + 1] = True
        i, j = np.nonzero(p2)
        m[i, j] = True
    return m


def columns_to_mesh(zlo: np.ndarray, zhi: np.ndarray, px: float) -> np.ndarray:
    """zlo, zhi: (H, W) массивы высот, пусто там, где zhi <= zlo.
    px — размер пикселя в мм. Возвращает треугольники (N, 3, 3)."""
    H, W = zlo.shape
    present = zhi > zlo + 1e-9
    zlo = np.where(present, zlo, np.nan)
    zhi = np.where(present, zhi, np.nan)

    def cx(cj):
        return cj * px

    def cy(ci):
        return (H - ci) * px

    tris = []

    # верх и низ (векторно)
    ii, jj = np.nonzero(present)
    if len(ii):
        x0, x1 = cx(jj), cx(jj + 1)
        y0, y1 = cy(ii), cy(ii + 1)          # y0 — верхний край пикселя, y1 — нижний
        for z, up in ((zhi[ii, jj], True), (zlo[ii, jj], False)):
            a = np.stack([x0, y0, z], 1)
            b = np.stack([x1, y0, z], 1)
            c = np.stack([x1, y1, z], 1)
            d = np.stack([x0, y1, z], 1)
            # при обходе a->d->c виден снизу вверх против часовой => нормаль +z
            if up:
                t1, t2 = np.stack([a, d, c], 1), np.stack([a, c, b], 1)
            else:
                t1, t2 = np.stack([a, c, d], 1), np.stack([a, b, c], 1)
            tris.append(t1)
            tris.append(t2)

    # высоты в углах (для разбиения стенок)
    pad_lo = np.full((H + 2, W + 2), np.nan)
    pad_hi = np.full((H + 2, W + 2), np.nan)
    pad_lo[1:-1, 1:-1] = zlo
    pad_hi[1:-1, 1:-1] = zhi
    corner_cache: dict[tuple[int, int], np.ndarray] = {}

    def breaks(ci, cj):
        key = (ci, cj)
        r = corner_cache.get(key)
        if r is None:
            vals = np.concatenate([
                pad_lo[ci:ci + 2, cj:cj + 2].ravel(),
                pad_hi[ci:ci + 2, cj:cj + 2].ravel(),
            ])
            r = np.unique(vals[~np.isnan(vals)])
            corner_cache[key] = r
        return r

    def interval_minus(a0, a1, b0, b1):
        if np.isnan(b0):
            return [(a0, a1)]
        out = []
        if b0 > a0 + 1e-9:
            out.append((a0, min(a1, b0)))
        if b1 < a1 - 1e-9:
            out.append((max(a0, b1), a1))
        return [(s, e) for s, e in out if e > s + 1e-9]

    wall = []

    def add_wall(A, B, z0, z1, normal):
        """A, B — углы (ci, cj) концов ребра; normal — наружная нормаль (nx, ny)."""
        LA = breaks(*A)
        LB = breaks(*B)
        L = LA[(LA >= z0 - 1e-9) & (LA <= z1 + 1e-9)]
        R = LB[(LB >= z0 - 1e-9) & (LB <= z1 + 1e-9)]
        pa = (cx(A[1]), cy(A[0]))
        pb = (cx(B[1]), cy(B[0]))
        i = j = 0
        while i < len(L) - 1 or j < len(R) - 1:
            if i < len(L) - 1 and (j == len(R) - 1 or L[i + 1] <= R[j + 1]):
                t = [(pa[0], pa[1], L[i]), (pb[0], pb[1], R[j]), (pa[0], pa[1], L[i + 1])]
                i += 1
            else:
                t = [(pa[0], pa[1], L[i]), (pb[0], pb[1], R[j]), (pb[0], pb[1], R[j + 1])]
                j += 1
            wall.append((t, normal))

    # горизонтальные рёбра (между строками i-1 и i): соседи по вертикали
    for di, dj, nrm in ((-1, 0, (0, 1)), (1, 0, (0, -1)), (0, -1, (-1, 0)), (0, 1, (1, 0))):
        ni, nj = ii + di, jj + dj
        inside = (ni >= 0) & (ni < H) & (nj >= 0) & (nj < W)
        nlo = np.full(len(ii), np.nan)
        nhi = np.full(len(ii), np.nan)
        nlo[inside] = zlo[ni[inside], nj[inside]]
        nhi[inside] = zhi[ni[inside], nj[inside]]
        a0, a1 = zlo[ii, jj], zhi[ii, jj]
        same = (~np.isnan(nlo)) & (np.abs(nlo - a0) < 1e-9) & (np.abs(nhi - a1) < 1e-9)
        for k in np.nonzero(~same)[0]:
            i0, j0 = int(ii[k]), int(jj[k])
            if di == -1:
                A, B = (i0, j0), (i0, j0 + 1)
            elif di == 1:
                A, B = (i0 + 1, j0), (i0 + 1, j0 + 1)
            elif dj == -1:
                A, B = (i0, j0), (i0 + 1, j0)
            else:
                A, B = (i0, j0 + 1), (i0 + 1, j0 + 1)
            for s, e in interval_minus(a0[k], a1[k], nlo[k], nhi[k]):
                add_wall(A, B, s, e, nrm)

    if wall:
        wt = np.array([w[0] for w in wall], dtype=np.float64)
        wn = np.array([w[1] for w in wall], dtype=np.float64)
        # ориентируем стенки наружу
        n = np.cross(wt[:, 1] - wt[:, 0], wt[:, 2] - wt[:, 0])
        flip = (n[:, 0] * wn[:, 0] + n[:, 1] * wn[:, 1]) < 0
        wt[flip] = wt[flip][:, [0, 2, 1]]
        tris.append(wt)
    if not tris:
        return np.zeros((0, 3, 3))
    return np.concatenate(tris)
