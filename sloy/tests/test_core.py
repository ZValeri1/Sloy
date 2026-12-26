"""Проверки ядра без сервера: python -m pytest tests/test_core.py  (или просто python tests/test_core.py)"""
import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app.heightmap import columns_to_mesh, fix_diagonals  # noqa: E402
from app.mesh import mesh_stats, read_stl, write_3mf, write_stl  # noqa: E402
from app.pricing import color_changes, price  # noqa: E402
from app.sign import SignParams, build_sign  # noqa: E402


def test_columns_are_closed():
    rng = np.random.default_rng(0)
    for _ in range(10):
        m = fix_diagonals(rng.random((12, 14)) < 0.7)
        hi = np.where(m, 1.0, 0.0)
        st = mesh_stats(columns_to_mesh(np.zeros_like(hi), hi, 0.5))
        assert st.consistent
        assert abs(st.volume_mm3 - m.sum() * 0.25) < 1e-6


def test_signs_are_closed():
    cases = [dict(kind="keychain", line1="Аня"),
             dict(kind="keychain", line1="Maxim", style="flush", border_mm=1.5),
             dict(kind="sign", line1="Кв. 42", line2="Ивановы", letter_mm=12, border_mm=2),
             dict(kind="sign", line1="Home", style="flush", shape="pill", font="serif", line2="x")]
    for c in cases:
        r = build_sign(SignParams.from_dict(c), px=0.5)
        for b in r.bodies:
            assert mesh_stats(b.tris).consistent, (c, b.part)


def test_stl_roundtrip_and_3mf():
    r = build_sign(SignParams(), px=0.5)
    t = r.bodies[0].tris
    back = read_stl(write_stl(t))
    assert back.shape == t.shape
    blob = write_3mf([(b.name, b.color, b.tris) for b in r.bodies])
    assert blob[:2] == b"PK"


def test_pricing():
    a, b = price(2.0, 1), price(2.0, 30)
    assert b.total > a.total and b.unit_price < a.unit_price
    assert color_changes([("#000", 0, 2.0), ("#FFF", 2.0, 3.0)]) == 1
    assert color_changes([("#000", 0, 2.0)]) == 0


if __name__ == "__main__":
    for name, fn in list(globals().items()):
        if name.startswith("test_"):
            fn()
            print("OK", name)
