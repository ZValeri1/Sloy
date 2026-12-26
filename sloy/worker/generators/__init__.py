"""Генераторы 3D-модели по фото. Каждый модуль даёт класс Generator с методом
generate(photo_path) -> np.ndarray (N,3,3), ось Z — вверх, единицы любые
(дальше модель масштабируется под выбранную клиентом высоту)."""
from __future__ import annotations

import importlib


def load(name: str):
    mod = importlib.import_module(f"worker.generators.{name}")
    return mod.Generator()
