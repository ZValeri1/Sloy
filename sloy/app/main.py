"""Веб-сервер «Слой». Запуск: python -m uvicorn app.main:app --port 8000"""
from __future__ import annotations

import base64
import io
import json
import re
import secrets
from pathlib import Path

import numpy as np
from PIL import Image
from starlette.applications import Starlette
from starlette.concurrency import run_in_threadpool
from starlette.exceptions import HTTPException
from starlette.requests import Request
from starlette.responses import (FileResponse, JSONResponse, RedirectResponse, Response)
from starlette.routing import Mount, Route
from starlette.staticfiles import StaticFiles
from starlette.templating import Jinja2Templates

from . import db, notify
from .config import CFG
from .i18n import LANGS, js_strings, t
from .operations import (MATERIALS, MODELS, PREVIEWS, UPLOADS, InputError, _clean, _ingest_stl, _prepare_order,
                         _sign_preview, check_token, clamp_qty, stats_quote)
from .sign import available_fonts

HERE = Path(__file__).parent
templates = Jinja2Templates(directory=str(HERE / "templates"))
MAX_STL_MB = 50


# ---------------------------------------------------------------- помощники

def lang_of(request: Request) -> str:
    q = request.query_params.get("lang")
    if q in LANGS:
        return q
    c = request.cookies.get("lang")
    return c if c in LANGS else "ru"


def render(request: Request, name: str, ctx: dict | None = None, status: int = 200):
    lang = lang_of(request)
    base = {
        "request": request, "lang": lang, "cfg": CFG,
        "materials": MATERIALS, "material_picker": True, "print_table": True, "studio_theme": True,
        "t": lambda key, **kw: t(key, lang, **kw),
        "site_name": CFG["site"]["name_en"] if lang == "en" else CFG["site"]["name"],
        "filaments": [f for f in CFG["filaments"] if f.get("in_stock", True)],
    }
    base.update(ctx or {})
    resp = templates.TemplateResponse(request, name, base, status_code=status)
    if request.query_params.get("lang") in LANGS:
        resp.set_cookie("lang", lang, max_age=3600 * 24 * 365, samesite="lax")
    return resp


async def read_json(request: Request) -> dict:
    try:
        data = await request.json()
    except Exception:
        raise HTTPException(400, "bad json")
    if not isinstance(data, dict):
        raise HTTPException(400, "bad json")
    return data


# ---------------------------------------------------------------- страницы

async def index(request: Request):
    return render(request, "index.html")


async def sign_page(request: Request):
    fonts = available_fonts()
    lang = lang_of(request)
    font_opts = [{"id": k, "label": v["en" if lang == "en" else "ru"]} for k, v in fonts.items()]
    strings = js_strings(lang, ["warn_thin_strokes", "warn_too_big", "warn_empty_text", "updating",
                                "per_piece", "colors_hint"])
    strings["colors_hint"] = t("colors_hint", lang, n=CFG["max_colors"])
    return render(request, "sign.html", {"fonts": font_opts, "js_strings": strings})


async def photo_page(request: Request):
    token = request.path_params.get("token")
    if token:
        check_token(token)
        if not db.get_job(token):
            return render(request, "notfound.html", status=404)
    lang = lang_of(request)
    strings = js_strings(lang, ["photo_queued", "photo_running", "photo_failed", "photo_done", "per_piece",
                                "upload_too_big"])
    return render(request, "photo.html", {"job_token": token or "", "js_strings": strings,
                                          "heights": CFG["figurine"]["heights_mm"],
                                          "default_h": CFG["figurine"]["default_height_mm"]})


async def upload_page(request: Request):
    token = request.path_params.get("token")
    if token:
        check_token(token)
        if not db.get_upload(token):
            return render(request, "notfound.html", status=404)
    lang = lang_of(request)
    strings = js_strings(lang, ["upload_not_watertight", "upload_too_big", "per_piece"])
    return render(request, "upload.html", {"upload_token": token or "", "js_strings": strings})


async def order_page(request: Request):
    token = check_token(request.path_params["token"])
    order = db.get_order(token)
    if not order:
        return render(request, "notfound.html", status=404)
    return render(request, "order.html", {"order": order, "statuses": db.ORDER_STATUSES,
                                          "fresh": request.query_params.get("new") == "1"})


async def privacy_page(request: Request):
    return render(request, "privacy.html")


async def set_lang(request: Request):
    code = request.path_params["code"]
    back = request.headers.get("referer") or "/"
    resp = RedirectResponse(back, status_code=303)
    if code in LANGS:
        resp.set_cookie("lang", code, max_age=3600 * 24 * 365, samesite="lax")
    return resp


# ---------------------------------------------------------------- конструктор

async def api_sign_preview(request: Request):
    data = await read_json(request)
    out = await run_in_threadpool(_sign_preview, data)
    return JSONResponse(out)


async def preview_file(request: Request):
    name = request.path_params["name"]
    if not re.match(r"^[0-9a-f]{16}_\d+\.stl$", name):
        raise HTTPException(404)
    path = PREVIEWS / name
    if not path.exists():
        raise HTTPException(404)
    return FileResponse(path, media_type="model/stl")


# ---------------------------------------------------------------- фото → фигурка

async def api_photo(request: Request):
    form = await request.form()
    f = form.get("photo")
    if f is None or not hasattr(f, "read"):
        raise HTTPException(400, "no photo")
    raw = await f.read()
    if len(raw) > CFG["figurine"]["max_photo_mb"] * 1024 * 1024:
        raise HTTPException(413, "photo too big")
    try:
        img = Image.open(io.BytesIO(raw))
        img = img.convert("RGBA") if img.mode in ("RGBA", "LA", "P") else img.convert("RGB")
    except Exception:
        raise HTTPException(400, "not an image")
    img.thumbnail((1024, 1024))
    name = f"{secrets.token_hex(8)}.png"
    img.save(UPLOADS / name)
    job = db.create_job(str(UPLOADS / name))
    return JSONResponse({"token": job["token"], "url": f"/photo/{job['token']}"})


async def api_photo_status(request: Request):
    token = check_token(request.path_params["token"])
    job = db.get_job(token)
    if not job:
        raise HTTPException(404)
    out = {"status": job["status"], "position": db.queue_position(token)}
    if job["status"] == "failed":
        out["error"] = (job.get("error") or "")[:200]
    if job["status"] == "done" and job.get("stats"):
        h = float(request.query_params.get("height_mm") or CFG["figurine"]["default_height_mm"])
        h = float(np.clip(h, 20, 200))
        qty = clamp_qty(request.query_params.get("quantity", 1))
        st = job["stats"]
        scale = h / st.get("ref_mm", st["size_mm"][2])
        out["estimate"] = stats_quote(st, scale, qty)
        out["model_url"] = f"/files/job/{token}.stl"
        out["watertight"] = st.get("watertight", False)
    return JSONResponse(out)


async def job_file(request: Request):
    token = check_token(request.path_params["token"])
    job = db.get_job(token)
    if not job or job["status"] != "done" or not job.get("result"):
        raise HTTPException(404)
    return FileResponse(job["result"], media_type="model/stl")


# ---------------------------------------------------------------- свой STL

async def api_upload(request: Request):
    form = await request.form(max_part_size=MAX_STL_MB * 1024 * 1024)
    f = form.get("model")
    if f is None or not hasattr(f, "read"):
        raise HTTPException(400, "no file")
    raw = await f.read()
    if len(raw) > MAX_STL_MB * 1024 * 1024:
        raise HTTPException(413, "file too big")
    try:
        out = await run_in_threadpool(_ingest_stl, raw, getattr(f, "filename", "model.stl") or "model.stl")
    except ValueError:
        return JSONResponse({"error": "not_stl"}, status_code=400)
    return JSONResponse(out)


async def api_upload_info(request: Request):
    token = check_token(request.path_params["token"])
    up = db.get_upload(token)
    if not up:
        raise HTTPException(404)
    scale = float(np.clip(float(request.query_params.get("scale") or 100), 10, 1000)) / 100
    qty = clamp_qty(request.query_params.get("quantity", 1))
    st = up["stats"]
    return JSONResponse({"model_url": f"/files/upload/{token}.stl", "filename": up["filename"],
                         "watertight": st.get("watertight", False),
                         "estimate": stats_quote(st, scale, qty)})


async def upload_file(request: Request):
    token = check_token(request.path_params["token"])
    up = db.get_upload(token)
    if not up:
        raise HTTPException(404)
    return FileResponse(up["path"], media_type="model/stl")


# ---------------------------------------------------------------- заказ

async def api_order(request: Request):
    data = await read_json(request)
    lang = lang_of(request)
    c = data.get("contact") or {}
    contact = {k: _clean(c.get(k), 500 if k == "comment" else 200) for k in
               ("name", "phone", "email", "telegram", "delivery_service", "delivery_city",
                "delivery_point", "comment")}
    if not contact["phone"] and not contact["email"]:
        return JSONResponse({"error": t("err_contact", lang)}, status_code=400)
    if contact["email"] and not re.match(r"^[^@\s]+@[^@\s]+\.[^@\s]+$", contact["email"]):
        return JSONResponse({"error": t("err_contact", lang)}, status_code=400)
    if not c.get("consent"):
        return JSONResponse({"error": t("err_consent", lang)}, status_code=400)
    services = {s["id"] for s in CFG["delivery"]["services"]}
    if contact["delivery_service"] not in services:
        contact["delivery_service"] = "pickup"

    kind, params, qty, est, files = await run_in_threadpool(_prepare_order, data)
    order = db.create_order(kind, params, qty, est, contact, lang)
    folder = MODELS / f"{order['id']:05d}_{order['token']}"
    folder.mkdir(parents=True, exist_ok=True)
    for name, blob in files:
        (folder / name).write_bytes(blob)
    (folder / "order.json").write_text(json.dumps(order, ensure_ascii=False, indent=2), encoding="utf-8")
    notify.order_created(order, str(request.base_url).rstrip("/") + f"/admin/o/{order['id']}")
    return JSONResponse({"token": order["token"], "url": f"/o/{order['token']}?new=1"})


# ---------------------------------------------------------------- админка

def require_admin(request: Request) -> None:
    pw = CFG["admin"].get("password")
    if not pw:
        raise HTTPException(403, "Задайте admin.password в settings.json и перезапустите сервер")
    auth = request.headers.get("authorization", "")
    if auth.startswith("Basic "):
        try:
            user, _, given = base64.b64decode(auth[6:]).decode().partition(":")
            if secrets.compare_digest(user, CFG["admin"]["user"]) and secrets.compare_digest(given, pw):
                return
        except Exception:
            pass
    raise HTTPException(401, headers={"WWW-Authenticate": 'Basic realm="admin"'})


async def admin_list(request: Request):
    require_admin(request)
    status = request.query_params.get("status")
    orders = db.list_orders(status if status in db.ORDER_STATUSES else None)
    jobs = db.list_jobs(20)
    return render(request, "admin.html", {"orders": orders, "jobs": jobs, "statuses": db.ORDER_STATUSES,
                                          "cur_status": status, "lang": "ru"})


def _order_folder(order: dict) -> Path:
    return MODELS / f"{order['id']:05d}_{order['token']}"


async def admin_order(request: Request):
    require_admin(request)
    order = db.get_order_by_id(int(request.path_params["oid"]))
    if not order:
        raise HTTPException(404)
    if request.method == "POST":
        form = await request.form()
        fp = form.get("final_price")
        db.update_order(order["id"], status=form.get("status") if form.get("status") in db.ORDER_STATUSES
                        else order["status"],
                        final_price=float(fp) if fp not in (None, "") else None,
                        admin_note=_clean(form.get("admin_note"), 2000))
        return RedirectResponse(f"/admin/o/{order['id']}", status_code=303)
    folder = _order_folder(order)
    files = sorted(p.name for p in folder.glob("*")) if folder.exists() else []
    cost = order["estimate"]
    margin = None
    try:
        g = cost["grams"] + cost.get("purge_g", 0)
        material = g * order["quantity"] * CFG["pricing"]["material_cost_per_g"]
        margin = {"material": round(material), "price": order.get("final_price") or cost["total"]}
    except (KeyError, TypeError):
        pass
    return render(request, "admin_order.html", {"order": order, "files": files,
                                                "statuses": db.ORDER_STATUSES, "margin": margin,
                                                "lang": "ru"})


async def admin_file(request: Request):
    require_admin(request)
    order = db.get_order_by_id(int(request.path_params["oid"]))
    name = request.path_params["name"]
    if not order or not re.match(r"^[\w.\-]+$", name):
        raise HTTPException(404)
    path = _order_folder(order) / name
    if not path.exists():
        raise HTTPException(404)
    return FileResponse(path, filename=f"order{order['id']}_{name}")


async def not_found(request: Request, exc: HTTPException):
    if request.url.path.startswith("/api/") or exc.status_code not in (404,):
        headers = getattr(exc, "headers", None)
        return JSONResponse({"error": exc.detail}, status_code=exc.status_code, headers=headers) \
            if request.url.path.startswith("/api/") else Response(str(exc.detail), exc.status_code,
                                                                  headers=headers)
    return render(request, "notfound.html", status=404)


routes = [
    Route("/", index),
    Route("/sign", sign_page),
    Route("/photo", photo_page),
    Route("/photo/{token}", photo_page),
    Route("/upload", upload_page),
    Route("/upload/{token}", upload_page),
    Route("/o/{token}", order_page),
    Route("/privacy", privacy_page),
    Route("/lang/{code}", set_lang),
    Route("/api/sign/preview", api_sign_preview, methods=["POST"]),
    Route("/api/photo", api_photo, methods=["POST"]),
    Route("/api/photo/{token}", api_photo_status),
    Route("/api/upload", api_upload, methods=["POST"]),
    Route("/api/upload/{token}", api_upload_info),
    Route("/api/order", api_order, methods=["POST"]),
    Route("/files/preview/{name}", preview_file),
    Route("/files/job/{token}.stl", job_file),
    Route("/files/upload/{token}.stl", upload_file),
    Route("/admin", admin_list),
    Route("/admin/o/{oid:int}", admin_order, methods=["GET", "POST"]),
    Route("/admin/file/{oid:int}/{name}", admin_file),
    Mount("/static", StaticFiles(directory=str(HERE / "static")), name="static"),
]

async def invalid_input(request: Request, exc: InputError):
    return await not_found(request, HTTPException(exc.status, str(exc) or None))


app = Starlette(routes=routes, exception_handlers={HTTPException: not_found, InputError: invalid_input})
