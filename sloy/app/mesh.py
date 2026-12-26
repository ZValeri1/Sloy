"""Работа с треугольными сетками без внешних 3D-библиотек (только numpy).

Сетка везде хранится как массив треугольников формы (N, 3, 3) в миллиметрах.
"""
from __future__ import annotations

import io
import struct
import zipfile
from dataclasses import dataclass

import numpy as np


# ---------------------------------------------------------------- STL

def read_stl(data: bytes) -> np.ndarray:
    """Читает двоичный или текстовый STL. Возвращает (N, 3, 3) float64."""
    if len(data) >= 84:
        n = struct.unpack_from("<I", data, 80)[0]
        if 84 + n * 50 == len(data):
            rec = np.dtype([("normal", "<f4", (3,)), ("v", "<f4", (3, 3)), ("attr", "<u2")])
            arr = np.frombuffer(data, dtype=rec, count=n, offset=84)
            return arr["v"].astype(np.float64)
    text = data.decode("utf-8", errors="ignore")
    if "vertex" not in text:
        raise ValueError("Файл не похож на STL")
    verts = []
    for line in text.splitlines():
        parts = line.strip().split()
        if len(parts) == 4 and parts[0] == "vertex":
            verts.append([float(p) for p in parts[1:]])
    if not verts or len(verts) % 3:
        raise ValueError("Повреждённый текстовый STL")
    return np.asarray(verts, dtype=np.float64).reshape(-1, 3, 3)


def write_stl(tris: np.ndarray, header: str = "sloy") -> bytes:
    tris = np.asarray(tris, dtype=np.float32)
    n = len(tris)
    normals = np.cross(tris[:, 1] - tris[:, 0], tris[:, 2] - tris[:, 0])
    ln = np.linalg.norm(normals, axis=1, keepdims=True)
    normals = np.divide(normals, ln, out=np.zeros_like(normals), where=ln > 0)
    rec = np.dtype([("normal", "<f4", (3,)), ("v", "<f4", (3, 3)), ("attr", "<u2")])
    arr = np.zeros(n, dtype=rec)
    arr["normal"] = normals
    arr["v"] = tris
    head = header.encode("ascii", "ignore")[:80].ljust(80, b" ")
    return head + struct.pack("<I", n) + arr.tobytes()


# ---------------------------------------------------------------- статистика

@dataclass
class MeshStats:
    triangles: int
    size_mm: tuple[float, float, float]
    volume_mm3: float
    area_mm2: float
    watertight: bool
    consistent: bool

    def as_dict(self) -> dict:
        return {
            "triangles": self.triangles,
            "size_mm": [round(s, 2) for s in self.size_mm],
            "volume_cm3": round(self.volume_mm3 / 1000, 2),
            "area_cm2": round(self.area_mm2 / 100, 1),
            "watertight": self.watertight,
            "consistent": self.consistent,
        }


def index_mesh(tris: np.ndarray, tol: float = 1e-4):
    """Склеивает совпадающие вершины. Возвращает (vertices, faces)."""
    flat = tris.reshape(-1, 3)
    keys = np.round(flat / tol).astype(np.int64)
    uniq, inv = np.unique(keys, axis=0, return_inverse=True)
    verts = np.zeros((len(uniq), 3))
    np.add.at(verts, inv.ravel(), flat)
    counts = np.bincount(inv.ravel(), minlength=len(uniq))[:, None]
    verts /= counts
    return verts, inv.reshape(-1, 3)


def check_manifold(tris: np.ndarray) -> tuple[bool, bool]:
    """(watertight, consistent): каждое ребро ровно у двух граней и
    ориентировано навстречу соседу."""
    if len(tris) == 0:
        return False, False
    _, f = index_mesh(tris)
    directed = np.concatenate([f[:, [0, 1]], f[:, [1, 2]], f[:, [2, 0]]])
    directed = directed[directed[:, 0] != directed[:, 1]]
    undirected = np.sort(directed, axis=1)
    _, ucount = np.unique(undirected, axis=0, return_counts=True)
    watertight = bool(np.all(ucount == 2))
    _, dcount = np.unique(directed, axis=0, return_counts=True)
    consistent = watertight and bool(np.all(dcount == 1))
    return watertight, consistent


def mesh_stats(tris: np.ndarray, check: bool = True) -> MeshStats:
    tris = np.asarray(tris, dtype=np.float64)
    if len(tris) == 0:
        return MeshStats(0, (0.0, 0.0, 0.0), 0.0, 0.0, False, False)
    lo, hi = tris.reshape(-1, 3).min(0), tris.reshape(-1, 3).max(0)
    cross = np.cross(tris[:, 1] - tris[:, 0], tris[:, 2] - tris[:, 0])
    area = 0.5 * np.linalg.norm(cross, axis=1).sum()
    volume = abs(np.einsum("ij,ij->i", tris[:, 0], np.cross(tris[:, 1], tris[:, 2])).sum() / 6.0)
    wt, cons = check_manifold(tris) if check else (False, False)
    return MeshStats(len(tris), tuple((hi - lo).tolist()), float(volume), float(area), wt, cons)


def drop_to_bed(tris: np.ndarray) -> np.ndarray:
    """Ставит модель на стол (z=0) и центрирует по X/Y."""
    flat = tris.reshape(-1, 3)
    lo, hi = flat.min(0), flat.max(0)
    shift = np.array([-(lo[0] + hi[0]) / 2, -(lo[1] + hi[1]) / 2, -lo[2]])
    return tris + shift


def scale_to_height(tris: np.ndarray, height_mm: float) -> np.ndarray:
    flat = tris.reshape(-1, 3)
    h = flat[:, 2].max() - flat[:, 2].min()
    if h <= 0:
        return tris
    return tris * (height_mm / h)


# ---------------------------------------------------------------- 3MF

def write_3mf(bodies: list[tuple[str, str, np.ndarray]]) -> bytes:
    """bodies: [(имя, '#RRGGBB', треугольники)]. Каждое тело — отдельный объект,
    чтобы в слайсере назначить ему свой пруток."""
    out = io.BytesIO()
    materials = []
    objects = []
    items = []
    for idx, (name, color, tris) in enumerate(bodies, start=1):
        v, f = index_mesh(tris)
        vx = "".join(f'<vertex x="{a:.4f}" y="{b:.4f}" z="{c:.4f}"/>' for a, b, c in v)
        tx = "".join(f'<triangle v1="{a}" v2="{b}" v3="{c}"/>' for a, b, c in f)
        materials.append(f'<base name="{_xml(name)}" displaycolor="{color.upper()}FF"/>')
        objects.append(
            f'<object id="{idx + 1}" name="{_xml(name)}" type="model" pid="1" pindex="{idx - 1}">'
            f"<mesh><vertices>{vx}</vertices><triangles>{tx}</triangles></mesh></object>"
        )
        items.append(f'<item objectid="{idx + 1}"/>')
    model = (
        '<?xml version="1.0" encoding="UTF-8"?>'
        '<model unit="millimeter" xml:lang="en-US" '
        'xmlns="http://schemas.microsoft.com/3dmanufacturing/core/2015/02">'
        f'<resources><basematerials id="1">{"".join(materials)}</basematerials>'
        f'{"".join(objects)}</resources><build>{"".join(items)}</build></model>'
    )
    content_types = (
        '<?xml version="1.0" encoding="UTF-8"?>'
        '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
        '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
        '<Default Extension="model" ContentType="application/vnd.ms-package.3dmanufacturing-3dmodel+xml"/>'
        "</Types>"
    )
    rels = (
        '<?xml version="1.0" encoding="UTF-8"?>'
        '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
        '<Relationship Target="/3D/3dmodel.model" Id="rel0" '
        'Type="http://schemas.microsoft.com/3dmanufacturing/2013/01/3dmodel"/>'
        "</Relationships>"
    )
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("[Content_Types].xml", content_types)
        z.writestr("_rels/.rels", rels)
        z.writestr("3D/3dmodel.model", model)
    return out.getvalue()


def _xml(s: str) -> str:
    return (s.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
             .replace('"', "&quot;"))
