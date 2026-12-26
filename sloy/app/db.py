"""SQLite: заказы и задачи генерации. Один файл data/sloy.db."""
from __future__ import annotations

import json
import secrets
import sqlite3
import threading
from datetime import datetime, timezone

from .config import DATA

DB_PATH = DATA / "sloy.db"
_local = threading.local()

ORDER_STATUSES = ["new", "confirmed", "printing", "shipped", "done", "cancelled"]
JOB_STATUSES = ["queued", "running", "done", "failed"]

SCHEMA = """
CREATE TABLE IF NOT EXISTS orders (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    token TEXT UNIQUE NOT NULL,
    created TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'new',
    kind TEXT NOT NULL,               -- sign | figurine | upload
    params TEXT NOT NULL,             -- json
    quantity INTEGER NOT NULL DEFAULT 1,
    estimate TEXT NOT NULL,           -- json
    final_price REAL,
    name TEXT, phone TEXT, email TEXT, telegram TEXT,
    delivery_service TEXT, delivery_city TEXT, delivery_point TEXT,
    comment TEXT, lang TEXT, admin_note TEXT
);
CREATE TABLE IF NOT EXISTS jobs (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    token TEXT UNIQUE NOT NULL,
    created TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'queued',
    photo TEXT NOT NULL,
    result TEXT,
    stats TEXT,
    error TEXT,
    started TEXT,
    finished TEXT
);
CREATE TABLE IF NOT EXISTS uploads (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    token TEXT UNIQUE NOT NULL,
    created TEXT NOT NULL,
    filename TEXT,
    path TEXT NOT NULL,
    stats TEXT NOT NULL
);
"""


def conn() -> sqlite3.Connection:
    c = getattr(_local, "c", None)
    if c is None:
        c = sqlite3.connect(DB_PATH, timeout=30)
        c.row_factory = sqlite3.Row
        c.execute("PRAGMA journal_mode=WAL")
        c.executescript(SCHEMA)
        _local.c = c
    return c


def now() -> str:
    return datetime.now(timezone.utc).astimezone().isoformat(timespec="seconds")


def new_token() -> str:
    return secrets.token_urlsafe(9)


def row(r: sqlite3.Row | None) -> dict | None:
    if r is None:
        return None
    d = dict(r)
    for k in ("params", "estimate", "stats"):
        if d.get(k):
            try:
                d[k] = json.loads(d[k])
            except (TypeError, ValueError):
                pass
    return d


# ---------------------------------------------------------------- заказы

def create_order(kind: str, params: dict, quantity: int, estimate: dict, contact: dict,
                 lang: str, *, commit: bool = True) -> dict:
    token = new_token()
    c = conn()
    c.execute(
        """INSERT INTO orders (token, created, kind, params, quantity, estimate, name, phone,
           email, telegram, delivery_service, delivery_city, delivery_point, comment, lang)
           VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
        (token, now(), kind, json.dumps(params, ensure_ascii=False), quantity,
         json.dumps(estimate, ensure_ascii=False), contact.get("name"), contact.get("phone"),
         contact.get("email"), contact.get("telegram"), contact.get("delivery_service"),
         contact.get("delivery_city"), contact.get("delivery_point"), contact.get("comment"), lang),
    )
    if commit:
        c.commit()
    return get_order(token)


def get_order(token: str) -> dict | None:
    return row(conn().execute("SELECT * FROM orders WHERE token=?", (token,)).fetchone())


def get_order_by_id(oid: int) -> dict | None:
    return row(conn().execute("SELECT * FROM orders WHERE id=?", (oid,)).fetchone())


def list_orders(status: str | None = None, limit: int = 200) -> list[dict]:
    q, a = "SELECT * FROM orders", []
    if status:
        q += " WHERE status=?"
        a.append(status)
    q += " ORDER BY id DESC LIMIT ?"
    a.append(limit)
    return [row(r) for r in conn().execute(q, a).fetchall()]


def update_order(oid: int, **fields) -> None:
    allowed = {"status", "final_price", "admin_note"}
    sets = {k: v for k, v in fields.items() if k in allowed}
    if not sets:
        return
    c = conn()
    c.execute(f"UPDATE orders SET {', '.join(k + '=?' for k in sets)} WHERE id=?",
              (*sets.values(), oid))
    c.commit()


# ---------------------------------------------------------------- задачи генерации

def create_job(photo_path: str) -> dict:
    token = new_token()
    c = conn()
    c.execute("INSERT INTO jobs (token, created, photo) VALUES (?,?,?)", (token, now(), photo_path))
    c.commit()
    return get_job(token)


def get_job(token: str) -> dict | None:
    return row(conn().execute("SELECT * FROM jobs WHERE token=?", (token,)).fetchone())


def queue_position(token: str) -> int:
    j = get_job(token)
    if not j or j["status"] != "queued":
        return 0
    return conn().execute(
        "SELECT COUNT(*) FROM jobs WHERE status IN ('queued','running') AND id<?", (j["id"],)
    ).fetchone()[0]


def claim_next_job(token: str | None = None) -> dict | None:
    """Атомарно берёт следующую задачу из очереди (для воркера)."""
    c = conn()
    with c:
        if token is None:
            r = c.execute("SELECT * FROM jobs WHERE status='queued' ORDER BY id LIMIT 1").fetchone()
        else:
            r = c.execute("SELECT * FROM jobs WHERE status='queued' AND token=?", (token,)).fetchone()
        if r is None:
            return None
        cur = c.execute("UPDATE jobs SET status='running', started=? WHERE id=? AND status='queued'",
                        (now(), r["id"]))
        if cur.rowcount != 1:
            return None
    return get_job(r["token"])


def finish_job(jid: int, result: str | None, stats: dict | None, error: str | None) -> None:
    c = conn()
    c.execute("UPDATE jobs SET status=?, result=?, stats=?, error=?, finished=? WHERE id=?",
              ("failed" if error else "done", result,
               json.dumps(stats, ensure_ascii=False) if stats else None, error, now(), jid))
    c.commit()


def requeue_stuck() -> int:
    """Если воркер упал посреди задачи — вернуть её в очередь при старте."""
    c = conn()
    n = c.execute("UPDATE jobs SET status='queued' WHERE status='running'").rowcount
    c.commit()
    return n


def list_jobs(limit: int = 50) -> list[dict]:
    return [row(r) for r in conn().execute("SELECT * FROM jobs ORDER BY id DESC LIMIT ?", (limit,))]


# ---------------------------------------------------------------- загруженные модели

def create_upload(filename: str, path: str, stats: dict) -> dict:
    token = new_token()
    c = conn()
    c.execute("INSERT INTO uploads (token, created, filename, path, stats) VALUES (?,?,?,?,?)",
              (token, now(), filename, path, json.dumps(stats)))
    c.commit()
    return get_upload(token)


def get_upload(token: str) -> dict | None:
    return row(conn().execute("SELECT * FROM uploads WHERE token=?", (token,)).fetchone())
