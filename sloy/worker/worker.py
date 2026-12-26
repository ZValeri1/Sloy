"""Воркер: берёт задачи «фото -> модель» из очереди и выполняет их по одной.

Запуск:  python -m worker.worker            (генератор из settings.json)
         python -m worker.worker --gen relief
Работает отдельно от сайта: сайт остаётся быстрым, а видеокарта занята
только здесь. Можно запускать и останавливать когда угодно — задачи ждут.
"""
from __future__ import annotations

import argparse
import time
import traceback

import numpy as np

from app import db
from app.config import CFG, DATA
from app.mesh import drop_to_bed, mesh_stats, scale_to_height, write_stl
from worker.generators import load

OUT = DATA / "models" / "jobs"
REF_HEIGHT = 60.0          # модель сохраняется высотой 60 мм, дальше масштабируется под заказ


def process(gen, job: dict) -> None:
    t0 = time.time()
    tris = gen.generate(job["photo"])
    if len(tris) == 0:
        raise ValueError("пустая модель")
    tris = np.asarray(tris, dtype=np.float64)
    if getattr(gen, "size_axis", "z") == "max":           # плашка лежит: «высота» = длинная сторона
        flat = tris.reshape(-1, 3)
        tris = tris * (REF_HEIGHT / (flat.max(0) - flat.min(0)).max())
    else:
        tris = scale_to_height(tris, REF_HEIGHT)
    tris = drop_to_bed(tris)
    st = mesh_stats(tris)
    OUT.mkdir(parents=True, exist_ok=True)
    path = OUT / f"{job['token']}.stl"
    path.write_bytes(write_stl(tris))
    stats = {"volume_mm3": st.volume_mm3, "area_mm2": st.area_mm2, "size_mm": list(st.size_mm),
             "watertight": st.consistent, "triangles": st.triangles, "ref_mm": REF_HEIGHT,
             "generator": gen.name, "seconds": round(time.time() - t0, 1)}
    db.finish_job(job["id"], str(path), stats, None)
    print(f"[worker] {job['token']}: готово за {stats['seconds']} с, {st.triangles} треуг., "
          f"замкнута: {st.consistent}")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--gen", default=CFG["figurine"].get("generator", "relief"))
    ap.add_argument("--once", action="store_true", help="выполнить очередь и выйти")
    args = ap.parse_args()
    n = db.requeue_stuck()
    if n:
        print(f"[worker] вернул в очередь незавершённых задач: {n}")
    print(f"[worker] загружаю генератор {args.gen}…")
    gen = load(args.gen)
    print("[worker] жду задачи. Остановить: Ctrl+C")
    while True:
        job = db.claim_next_job()
        if job is None:
            if args.once:
                return
            time.sleep(2)
            continue
        print(f"[worker] задача {job['token']}")
        try:
            process(gen, job)
        except Exception as e:
            traceback.print_exc()
            db.finish_job(job["id"], None, None, str(e)[:500])


if __name__ == "__main__":
    main()
