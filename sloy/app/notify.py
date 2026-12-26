"""Уведомления в Telegram о новых заказах. Без токена — просто пишет в консоль."""
from __future__ import annotations

import json
import threading
import urllib.parse
import urllib.request

from .config import CFG

KIND_RU = {"sign": "Надпись", "figurine": "Фигурка по фото", "upload": "Своя модель"}


def _send(text: str) -> None:
    tg = CFG["telegram"]
    if not tg.get("bot_token") or not tg.get("chat_id"):
        print("[notify] Telegram не настроен. Сообщение:\n" + text)
        return
    url = f"https://api.telegram.org/bot{tg['bot_token']}/sendMessage"
    data = urllib.parse.urlencode({"chat_id": tg["chat_id"], "text": text,
                                   "disable_web_page_preview": "true"}).encode()
    try:
        with urllib.request.urlopen(url, data=data, timeout=15) as r:
            json.loads(r.read())
    except Exception as e:  # сеть не должна ронять оформление заказа
        print(f"[notify] не удалось отправить в Telegram: {e}")


def order_created(order: dict, admin_url: str) -> None:
    est = order.get("estimate") or {}
    lines = [
        f"Новый заказ №{order['id']} — {KIND_RU.get(order['kind'], order['kind'])}",
        f"Кол-во: {order['quantity']}, оценка: {est.get('total', '?')} ₽, ~{est.get('grams', '?')} г/шт",
        f"Клиент: {order.get('name') or '—'}",
    ]
    for label, key in (("Телефон", "phone"), ("Почта", "email"), ("Telegram", "telegram")):
        if order.get(key):
            lines.append(f"{label}: {order[key]}")
    lines.append(f"Доставка: {order.get('delivery_service') or '—'}, {order.get('delivery_city') or ''} "
                 f"{order.get('delivery_point') or ''}".strip())
    if order.get("comment"):
        lines.append(f"Комментарий: {order['comment']}")
    lines.append(admin_url)
    threading.Thread(target=_send, args=("\n".join(lines),), daemon=True).start()
