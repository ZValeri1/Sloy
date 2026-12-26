"""Оценка граммов, времени и цены. Без слайсера — по объёму и площади модели.
Точность ±20–30 %: финальную цену вы подтверждаете в админке перед печатью."""
from __future__ import annotations

import math
from dataclasses import dataclass, asdict

from .config import CFG


@dataclass
class Estimate:
    grams: float
    hours: float
    color_changes: int
    purge_g: float
    unit_price: float
    quantity: int
    discount: float
    total: float
    material_cost: float           # только для админки

    def public(self) -> dict:
        d = asdict(self)
        d.pop("material_cost")
        d["grams"] = round(self.grams, 1)
        d["hours"] = round(self.hours, 2)
        d["purge_g"] = round(self.purge_g, 1)
        return d


def grams_from_geometry(volume_mm3: float, area_mm2: float) -> float:
    pr = CFG["printer"]
    shell = min(volume_mm3, area_mm2 * pr["wall_mm"])   # стенки + сплошные верх/низ ≈ площадь × 0.84 мм
    inner = max(volume_mm3 - shell, 0.0)
    plastic_mm3 = shell + inner * pr["infill"]
    return plastic_mm3 * pr["density_g_cm3"] / 1000.0


def color_changes(bodies_z: list[tuple[str, float, float]]) -> int:
    """bodies_z: [(цвет, zlo, zhi)]. Считает смены прутка по слоям: в каждом
    слое печатаем цвета по очереди, следующий слой начинаем с последнего цвета."""
    if not bodies_z:
        return 0
    layer = CFG["printer"]["layer_mm"]
    top = max(z1 for _, _, z1 in bodies_z)
    n_layers = max(1, int(math.ceil(top / layer - 1e-6)))
    changes, last = 0, None
    for k in range(n_layers):
        zc = (k + 0.5) * layer
        cols = []
        for c, z0, z1 in bodies_z:
            if z0 - 1e-6 <= zc <= z1 + 1e-6 and c not in cols:
                cols.append(c)
        if not cols:
            continue
        if last in cols:                       # начинаем слой с текущего цвета
            cols.remove(last)
            cols.insert(0, last)
        for c in cols:
            if last is not None and c != last:
                changes += 1
            last = c
    return changes


def price(grams: float, quantity: int = 1, changes: int = 0, extra_hours: float = 0.0) -> Estimate:
    """Цена позиции: подготовка (один раз) + за каждую штуку граммы, часы и смены цвета."""
    pc, pr = CFG["pricing"], CFG["printer"]
    quantity = max(1, int(quantity))
    purge = changes * pr["purge_g_per_color_change"]
    hours = grams / pr["print_rate_g_h"] + changes * pr["minutes_per_color_change"] / 60 + extra_hours
    unit = grams * pc["price_per_g"] + hours * pc["price_per_hour"] + changes * pc["price_per_color_change"]
    discount = 0.0
    for qty_from, d in sorted(pc.get("quantity_discounts", [])):
        if quantity >= qty_from:
            discount = d
    step = pc.get("round_to", 10) or 1
    total = pc["setup_fee"] + unit * quantity * (1 - discount)
    total = max(total, pc["min_item_price"] * quantity)
    total = math.ceil(total / step) * step
    cost = (grams + purge) * quantity * pc["material_cost_per_g"]
    return Estimate(grams, hours * quantity, changes, purge, round(total / quantity, 1), quantity,
                    discount, total, round(cost, 1))
