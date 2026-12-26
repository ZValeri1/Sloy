"""Настройки. Значения по умолчанию ниже; свои — в файле settings.json рядом
с папкой app (он создаётся при первом запуске). Перезапустите сервер после правки."""
from __future__ import annotations

import copy
import json
import os
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA = Path(os.environ.get("SLOY_DATA", ROOT / "data"))
SETTINGS_FILE = Path(os.environ.get("SLOY_SETTINGS", ROOT / "settings.json"))

DEFAULTS: dict = {
    "site": {
        "name": "Слой",
        "name_en": "Sloy",
        "city": "",
        "contact_telegram": "",          # @ник для связи, показывается на сайте
        "contact_email": "",
    },
    "admin": {
        "user": "admin",
        "password": "",                  # обязательно задайте! пусто = админка закрыта
    },
    "telegram": {
        "bot_token": "",                 # от @BotFather
        "chat_id": "",                   # ваш chat id (узнать: @userinfobot)
    },
    # Пруток, который у вас есть. Клиент выбирает цвета только из этого списка.
    "filaments": [
        {"id": "white", "ru": "Белый", "en": "White", "hex": "#F4F5F7", "in_stock": True},
        {"id": "black", "ru": "Чёрный", "en": "Black", "hex": "#22252B", "in_stock": True},
        {"id": "blue", "ru": "Синий", "en": "Blue", "hex": "#2F5BEA", "in_stock": True},
        {"id": "yellow", "ru": "Жёлтый", "en": "Yellow", "hex": "#F2B705", "in_stock": True},
        {"id": "mint", "ru": "Мятный", "en": "Mint", "hex": "#2FBF8F", "in_stock": True},
        {"id": "pink", "ru": "Розовый", "en": "Pink", "hex": "#F0627A", "in_stock": True},
        {"id": "red", "ru": "Красный", "en": "Red", "hex": "#D7263D", "in_stock": True},
        {"id": "grey", "ru": "Серый", "en": "Grey", "hex": "#8A929E", "in_stock": True},
    ],
    "max_colors": 4,
    "pricing": {
        "currency": "₽",
        "material_cost_per_g": 1.5,      # ваша себестоимость пластика, для админки
        "price_per_g": 5.0,              # цена грамма для клиента
        "price_per_hour": 25.0,          # цена часа работы принтера
        "setup_fee": 40.0,               # подготовка одной позиции (слайсинг, снятие, упаковка)
        "price_per_color_change": 1.0,   # каждая смена прутка на AD5X (промывка + время)
        "min_item_price": 5.0,           # мелочь от 20 шт. выходит ~8 ₽/шт, как у конкурентов
        "min_order_price": 200.0,
        "round_to": 10,
        "quantity_discounts": [[10, 0.10], [30, 0.20]],   # от 10 шт −10%, от 30 шт −20%
    },
    "printer": {
        "density_g_cm3": 1.24,           # PLA
        "wall_mm": 0.84,                 # 2 периметра по 0.42
        "infill": 0.15,
        "print_rate_g_h": 18.0,          # средняя скорость подачи пластика
        "layer_mm": 0.2,
        "minutes_per_color_change": 0.8,
        "purge_g_per_color_change": 0.6,
        "bed_mm": [220, 220, 220],
    },
    "figurine": {
        "heights_mm": [40, 60, 80, 100],
        "default_height_mm": 60,
        "generator": "relief",           # relief (без видеокарты) | hunyuan_mini (нейросеть, ~6 ГБ VRAM)
        "max_photo_mb": 12,
    },
    "delivery": {
        "services": [
            {"id": "cdek", "ru": "СДЭК, пункт выдачи", "en": "CDEK pickup point"},
            {"id": "ozon", "ru": "Ozon, пункт выдачи", "en": "Ozon pickup point"},
            {"id": "yandex", "ru": "Яндекс Доставка, пункт выдачи", "en": "Yandex pickup point"},
            {"id": "post", "ru": "Почта России", "en": "Russian Post"},
            {"id": "pickup", "ru": "Самовывоз", "en": "Pick up myself"},
        ],
        "note_ru": "Доставку оплачиваете при получении по тарифу службы.",
        "note_en": "You pay for delivery on receipt, at the carrier's rate.",
    },
}


def _merge(base: dict, extra: dict) -> dict:
    out = copy.deepcopy(base)
    for k, v in extra.items():
        if isinstance(v, dict) and isinstance(out.get(k), dict):
            out[k] = _merge(out[k], v)
        else:
            out[k] = v
    return out


def load() -> dict:
    if not SETTINGS_FILE.exists():
        SETTINGS_FILE.write_text(json.dumps(DEFAULTS, ensure_ascii=False, indent=2), encoding="utf-8")
        return copy.deepcopy(DEFAULTS)
    user = json.loads(SETTINGS_FILE.read_text(encoding="utf-8"))
    return _merge(DEFAULTS, user)


CFG = load()
for sub in ("uploads", "models", "previews"):
    (DATA / sub).mkdir(parents=True, exist_ok=True)


def filament_by_hex(hex_: str) -> dict | None:
    for f in CFG["filaments"]:
        if f["hex"].upper() == (hex_ or "").upper():
            return f
    return None


def filament_by_id(fid: str) -> dict | None:
    for f in CFG["filaments"]:
        if f["id"] == fid:
            return f
    return None
