"""Сквозная проверка сайта: python tests/smoke_test.py http://127.0.0.1:8000 <пароль админки>
Запускайте на пустой базе (без папки data): тест сам запускает воркер и правит заказ №1."""
import base64
import io
import json
import subprocess
import sys
import time
import urllib.error
import urllib.request
import uuid

from PIL import Image, ImageDraw

BASE = sys.argv[1] if len(sys.argv) > 1 else "http://127.0.0.1:8000"
PW = sys.argv[2] if len(sys.argv) > 2 else ""


def req(path, data=None, headers=None, method=None):
    r = urllib.request.Request(BASE + path, data=data, headers=headers or {}, method=method)
    try:
        with urllib.request.urlopen(r, timeout=120) as resp:
            return resp.status, resp.read(), dict(resp.headers)
    except urllib.error.HTTPError as e:
        return e.code, e.read(), dict(e.headers)


def jpost(path, obj):
    s, b, _ = req(path, json.dumps(obj).encode(), {"Content-Type": "application/json"})
    return s, json.loads(b or b"{}")


def multipart(path, field, filename, blob, ctype):
    bnd = uuid.uuid4().hex
    body = (f"--{bnd}\r\nContent-Disposition: form-data; name=\"{field}\"; filename=\"{filename}\"\r\n"
            f"Content-Type: {ctype}\r\n\r\n").encode() + blob + f"\r\n--{bnd}--\r\n".encode()
    s, b, _ = req(path, body, {"Content-Type": f"multipart/form-data; boundary={bnd}"})
    return s, json.loads(b or b"{}")


def check(cond, msg):
    print(("OK   " if cond else "FAIL ") + msg)
    if not cond:
        check.failed += 1


check.failed = 0
contact = {"name": "Тест", "phone": "+7 900 000-00-00", "delivery_service": "cdek",
           "delivery_city": "Екатеринбург", "delivery_point": "ул. Ленина, 1", "consent": True}

# страницы
for p in ["/", "/sign", "/photo", "/upload", "/privacy", "/?lang=en", "/sign?lang=en"]:
    s, b, _ = req(p)
    check(s == 200, f"страница {p}: {s}")
s, _, _ = req("/o/doesnotexist")
check(s == 404, "несуществующий заказ -> 404")

# конструктор
params = {"kind": "keychain", "line1": "Тест", "line2": "", "font": "bold", "letter_mm": 7,
          "shape": "rounded", "style": "raised", "border_mm": 0,
          "colors": {"base": "white", "text": "black", "text2": "blue", "border": "blue"}}
s, j = jpost("/api/sign/preview", {"params": params, "quantity": 1})
check(s == 200 and len(j.get("bodies", [])) == 2, f"превью брелока: {s}, тел {len(j.get('bodies', []))}")
print("     цена:", j.get("estimate"))
s, b, _ = req(j["bodies"][0]["url"])
check(s == 200 and len(b) > 84, "файл превью отдаётся")
s, j2 = jpost("/api/sign/preview", {"params": {**params, "colors": {**params["colors"], "text": "red"}},
                                     "quantity": 20})
check(j2["bodies"][0]["url"] == j["bodies"][0]["url"], "смена цвета не перестраивает модель")
check(j2["estimate"]["total"] > j["estimate"]["total"], f"20 шт дороже 1 шт: {j2['estimate']['total']}")
s, j3 = jpost("/api/sign/preview", {"params": {**params, "colors": {"base": "nope"}}})
check(s == 400, "неизвестный цвет -> 400")
big = {**params, "kind": "sign", "line1": "Очень длинная надпись тут", "letter_mm": 30}
s, j4 = jpost("/api/sign/preview", {"params": big})
check("too_big" in j4.get("warnings", []), f"слишком большая табличка: {j4.get('warnings')}")

s, o = jpost("/api/order", {"kind": "sign", "params": params, "quantity": 3, "contact": {**contact, "phone": ""}})
check(s == 400, "заказ без контакта -> 400")
s, o = jpost("/api/order", {"kind": "sign", "params": params, "quantity": 3, "contact": {**contact, "consent": False}})
check(s == 400, "заказ без согласия -> 400")
s, o = jpost("/api/order", {"kind": "sign", "params": {**params, "style": "flush", "border_mm": 1.4,
                                                     "line2": "2026"}, "quantity": 3, "contact": contact})
check(s == 200 and "url" in o, f"заказ надписи: {s} {o}")
s, b, _ = req(o["url"])
check(s == 200 and "Тест".encode() in b, "страница заказа открывается")

# свой STL: берём превью брелока как «загруженный» файл
stl = req(j["bodies"][0]["url"])[1]
s, u = multipart("/api/upload", "model", "my.stl", stl, "model/stl")
check(s == 200 and "token" in u, f"загрузка STL: {s}")
s, b, _ = req(f"/api/upload/{u['token']}?scale=200&quantity=2")
info = json.loads(b)
check(s == 200 and info["watertight"], f"инфо по STL, замкнута: {info.get('watertight')}, {info['estimate']}")
s, b, _ = req(f"/upload/{u['token']}")
check(s == 200, "страница загруженной модели")
s, _ = multipart("/api/upload", "model", "bad.stl", b"hello", "model/stl")
check(s == 400, "мусор вместо STL -> 400")
s, o2 = jpost("/api/order", {"kind": "upload", "upload": u["token"], "scale": 150, "color": "mint",
                             "quantity": 1, "contact": {**contact, "phone": "", "email": "a@b.ru"}})
check(s == 200, f"заказ своего STL: {s}")

# фото
img = Image.new("RGB", (640, 480), "white")
ImageDraw.Draw(img).ellipse((180, 80, 460, 400), fill=(40, 120, 220))
ImageDraw.Draw(img).rectangle((300, 40, 340, 120), fill=(40, 120, 220))
buf = io.BytesIO()
img.save(buf, "JPEG")
s, p = multipart("/api/photo", "photo", "cat.jpg", buf.getvalue(), "image/jpeg")
check(s == 200 and "token" in p, f"загрузка фото: {s}")
s, b, _ = req(f"/api/photo/{p['token']}")
check(json.loads(b)["status"] == "queued", "задача в очереди")
s, bad = multipart("/api/photo", "photo", "x.jpg", b"notimage", "image/jpeg")
check(s == 400, "не картинка -> 400")
print("     запускаю воркер --once…")
subprocess.run([sys.executable, "-m", "worker.worker", "--gen", "relief", "--once"], check=False)
s, b, _ = req(f"/api/photo/{p['token']}?height_mm=80&quantity=2")
st = json.loads(b)
check(st["status"] == "done" and st.get("watertight"), f"модель по фото: {st.get('status')}, {st.get('estimate')}, {st.get('error')}")
s, b, _ = req(st.get("model_url", "/x"))
check(s == 200 and len(b) > 84, "STL фигурки отдаётся")
s, o3 = jpost("/api/order", {"kind": "figurine", "job": p["token"], "height_mm": 80, "color": "yellow",
                             "quantity": 2, "contact": contact})
check(s == 200, f"заказ фигурки: {s}")

# админка
s, _, _ = req("/admin")
check(s in (401, 403), f"админка без пароля закрыта: {s}")
auth = {"Authorization": "Basic " + base64.b64encode(f"admin:{PW}".encode()).decode()}
s, b, _ = req("/admin", headers=auth)
check(s == 200 and "Заказы".encode() in b, f"админка с паролем: {s}")
s, b, _ = req("/admin/o/1", headers=auth)
check(s == 200 and b"model.3mf" in b, "карточка заказа с файлами")
s, b, h = req("/admin/file/1/model.3mf", headers=auth)
check(s == 200 and b[:2] == b"PK", "3MF скачивается")
body = "status=confirmed&final_price=320&admin_note=ok".encode()
s, _, _ = req("/admin/o/1", body, {**auth, "Content-Type": "application/x-www-form-urlencoded"})
check(s in (200, 303), f"смена статуса: {s}")
s, b, _ = req(o["url"].split("?")[0])
check("320".encode() in b, "клиент видит подтверждённую цену")
s, _, _ = req("/admin/file/1/..%2F..%2Fsettings.json", headers=auth)
check(s == 404, "нельзя выйти из папки заказа")

print("\nИТОГ:", "всё в порядке" if not check.failed else f"ошибок: {check.failed}")
sys.exit(1 if check.failed else 0)
