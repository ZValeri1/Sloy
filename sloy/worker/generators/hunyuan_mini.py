"""Hunyuan3D-2mini (Tencent): фото -> форма. Только форма, без текстуры:
для печати текстура не нужна, а видеопамяти нужно ~5–6 ГБ вместо 16–24.

Установка (один раз, в отдельном окружении воркера):
    git clone https://github.com/Tencent/Hunyuan3D-2
    cd Hunyuan3D-2
    pip install -r requirements.txt
    pip install -e .
Веса скачаются с Hugging Face при первом запуске (несколько ГБ).
Лицензия — Tencent Hunyuan Community License: прочитайте условия
(в т.ч. территориальные ограничения) до коммерческого использования.

Проверено по README репозитория; если API поменялся — правьте здесь.
"""
from __future__ import annotations

import io
import os

import numpy as np

from app.mesh import read_stl

MODEL = os.environ.get("HY3D_MODEL", "tencent/Hunyuan3D-2mini")
SUBFOLDER = os.environ.get("HY3D_SUBFOLDER", "hunyuan3d-dit-v2-mini-turbo")
MAX_FACES = int(os.environ.get("HY3D_MAX_FACES", "60000"))


class Generator:
    name = "hunyuan_mini"

    def __init__(self):
        import torch
        from hy3dgen.rembg import BackgroundRemover
        from hy3dgen.shapegen import (DegenerateFaceRemover, FaceReducer, FloaterRemover,
                                      Hunyuan3DDiTFlowMatchingPipeline)
        self.torch = torch
        self.rembg = BackgroundRemover()
        self.pipe = Hunyuan3DDiTFlowMatchingPipeline.from_pretrained(
            MODEL, subfolder=SUBFOLDER, use_safetensors=True)
        if "turbo" in SUBFOLDER and hasattr(self.pipe, "enable_flashvdm"):
            self.pipe.enable_flashvdm()
        self.cleaners = [FloaterRemover(), DegenerateFaceRemover()]
        self.reducer = FaceReducer()

    def generate(self, photo_path: str) -> np.ndarray:
        from PIL import Image
        image = Image.open(photo_path).convert("RGBA")
        if image.getextrema()[3][0] == 255:            # нет прозрачности — убираем фон
            image = self.rembg(image.convert("RGB"))
        steps = 5 if "turbo" in SUBFOLDER else 30
        with self.torch.inference_mode():
            mesh = self.pipe(image=image, num_inference_steps=steps, octree_resolution=380,
                             num_chunks=20000, generator=self.torch.manual_seed(12345),
                             output_type="trimesh")[0]
        for c in self.cleaners:
            mesh = c(mesh)
        mesh = self.reducer(mesh, max_facenum=MAX_FACES)
        self.torch.cuda.empty_cache()
        buf = io.BytesIO()
        mesh.export(buf, file_type="stl")
        tris = read_stl(buf.getvalue())
        # Hunyuan выдаёт Y вверх (как glTF) -> переводим в Z вверх, как в слайсере
        return tris[..., [0, 2, 1]] * np.array([1, -1, 1])
