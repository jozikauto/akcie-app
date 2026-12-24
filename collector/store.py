"""SQLite storage, its text dump and the price history.

The database file is only a working copy. `history.sql` is the durable record: it is committed to git, has a
stable row order, and the database is rebuilt from it when it is missing or when the two do not belong together
(for example after a git pull brought a newer dump).
"""
from __future__ import annotations

import hashlib
import sqlite3
from datetime import date, timedelta
from pathlib import Path

from .config import KEEP_DAYS
from .rules import Offer
from .util import atomic_write_text

SCHEMA = """CREATE TABLE offers(
 id TEXT PRIMARY KEY, shop TEXT NOT NULL, name TEXT NOT NULL, brand TEXT, size TEXT, product_key TEXT NOT NULL,
 foods TEXT NOT NULL, price REAL NOT NULL, original_price REAL, discount_pct INTEGER,
 unit_price REAL, unit_per TEXT, unit_source TEXT, valid_from TEXT NOT NULL, valid_to TEXT NOT NULL,
 card INTEGER NOT NULL, coupon INTEGER NOT NULL, min_pieces INTEGER, leaflet_url TEXT,
 first_seen TEXT NOT NULL, last_seen TEXT NOT NULL, current INTEGER NOT NULL);
CREATE TABLE runs(
 day TEXT PRIMARY KEY, finished_at TEXT NOT NULL, status TEXT NOT NULL, reason TEXT,
 total INTEGER NOT NULL, lidl INTEGER NOT NULL, kaufland INTEGER NOT NULL, billa INTEGER NOT NULL,
 coop INTEGER NOT NULL, fresh INTEGER NOT NULL);
CREATE TABLE ai_answers(
 question TEXT PRIMARY KEY, food TEXT NOT NULL, product TEXT NOT NULL, answer TEXT NOT NULL,
 model TEXT NOT NULL, day TEXT NOT NULL);
"""
TABLES = {"offers": "id", "runs": "day", "ai_answers": "question"}


def _dump_mark(text: str) -> str:
    return hashlib.sha256(text.replace("\r\n", "\n").encode()).hexdigest()


def dump_text(db: sqlite3.Connection) -> str:
    lines = ["-- Written by the collector. Restored automatically; do not edit by hand."]
    lines += [SCHEMA.rstrip()]
    for table, key in TABLES.items():
        columns = [row[1] for row in db.execute(f"PRAGMA table_info({table})")]
        quoted = " || ',' || ".join(f"quote({c})" for c in columns)
        for (values,) in db.execute(f"SELECT {quoted} FROM {table} ORDER BY {key}"):
            lines.append(f"INSERT INTO {table} VALUES({values});")
    return "\n".join(lines) + "\n"


def write_dump(db: sqlite3.Connection, path: Path) -> None:
    text = dump_text(db)
    atomic_write_text(path, text)
    db.execute("CREATE TABLE IF NOT EXISTS local_state(name TEXT PRIMARY KEY, value TEXT)")
    db.execute("INSERT OR REPLACE INTO local_state VALUES('dump', ?)", (_dump_mark(text),))
    db.commit()


def _allowed(action, first, second, database, trigger) -> int:
    """While restoring, only creating the known tables and filling them is possible."""
    fine = {sqlite3.SQLITE_INSERT, sqlite3.SQLITE_CREATE_TABLE, sqlite3.SQLITE_CREATE_INDEX, sqlite3.SQLITE_READ,
            sqlite3.SQLITE_UPDATE, sqlite3.SQLITE_SELECT, sqlite3.SQLITE_TRANSACTION, sqlite3.SQLITE_REINDEX,
            sqlite3.SQLITE_FUNCTION}
    return sqlite3.SQLITE_OK if action in fine else sqlite3.SQLITE_DENY


def open_db(path: Path, dump: Path) -> sqlite3.Connection:
    path, dump = Path(path), Path(dump)
    path.parent.mkdir(parents=True, exist_ok=True)
    text = dump.read_text("utf-8") if dump.exists() else None
    if path.exists():
        db = sqlite3.connect(path)
        try:
            row = db.execute("SELECT value FROM local_state WHERE name='dump'").fetchone()
            if text is None or (row and row[0] == _dump_mark(text)):
                return db
        except sqlite3.DatabaseError:
            if text is None:
                db.close()
                raise
        db.close()
        for name in (path, Path(f"{path}-journal"), Path(f"{path}-wal"), Path(f"{path}-shm")):
            name.unlink(missing_ok=True)
    temp = Path(f"{path}-new")
    temp.unlink(missing_ok=True)
    db = sqlite3.connect(temp)
    try:
        if text is not None:
            db.set_authorizer(_allowed)
        db.executescript("BEGIN;\n" + (text if text is not None else SCHEMA) + "\nCOMMIT;")
        db.set_authorizer(None)
        db.execute("CREATE TABLE local_state(name TEXT PRIMARY KEY, value TEXT)")
        if text is not None:
            db.execute("INSERT INTO local_state VALUES('dump', ?)", (_dump_mark(text),))
        db.commit()
    except BaseException:
        db.close()
        temp.unlink(missing_ok=True)
        raise
    db.close()
    temp.replace(path)
    return sqlite3.connect(path)


# ---------------------------------------------------------------- offers and runs

_COLUMNS = ("shop", "name", "brand", "size", "product_key", "foods", "price", "original_price", "discount_pct",
            "unit_price", "unit_per", "unit_source", "valid_from", "valid_to", "card", "coupon", "min_pieces",
            "leaflet_url")


def save_offers(db: sqlite3.Connection, offers: list, today: date) -> None:
    """Insert new offers, refresh known ones. Running twice changes nothing. The caller commits."""
    day = today.isoformat()
    db.execute("UPDATE offers SET current = 0 WHERE current <> 0")
    names = ", ".join(_COLUMNS)
    refresh = ", ".join(f"{c} = excluded.{c}" for c in _COLUMNS)
    for o in offers:
        values = (o.shop, o.name, o.brand, o.size, o.key, " ".join(o.foods), o.price, o.original_price,
                  o.discount_pct, o.unit_price, o.unit_per, o.unit_source, o.valid_from, o.valid_to,
                  int(o.card), int(o.coupon), o.min_pieces, o.leaflet_url)
        db.execute(f"INSERT INTO offers(id, {names}, first_seen, last_seen, current) "
                   f"VALUES(?{', ?' * len(_COLUMNS)}, ?, ?, 1) "
                   f"ON CONFLICT(id) DO UPDATE SET {refresh}, last_seen = excluded.last_seen, current = 1",
                   (o.id, *values, day, day))
    db.execute("DELETE FROM offers WHERE valid_to < ?", ((today - timedelta(KEEP_DAYS)).isoformat(),))


def save_run(db: sqlite3.Connection, day: str, finished_at: str, status: str, reason: str | None, counts: dict) -> None:
    """One row for each Bratislava day, however many runs it had. The best knowledge of the day stays:
    the last good run, else the last run refused as low, else the last failed fetch."""
    keep = {"ok": "", "refused-low": " WHERE runs.status <> 'ok'"}.get(status, " WHERE runs.status = excluded.status")
    db.execute("INSERT INTO runs VALUES(?,?,?,?,?,?,?,?,?,?) ON CONFLICT(day) DO UPDATE SET "
               "finished_at=excluded.finished_at, status=excluded.status, reason=excluded.reason, total=excluded.total,"
               "lidl=excluded.lidl, kaufland=excluded.kaufland, billa=excluded.billa, coop=excluded.coop,"
               "fresh=excluded.fresh" + keep,
               (day, finished_at, status, reason, sum(counts.values()),
                *(counts.get(s, 0) for s in ("lidl", "kaufland", "billa", "coop", "fresh"))))


def runs(db: sqlite3.Connection, until: str) -> list:
    """Days up to and including `until`, newest first, one row each: dicts with day, status, total and one count for each shop."""
    cursor = db.execute("SELECT * FROM runs WHERE day <= ? ORDER BY day DESC LIMIT 30", (until,))
    names = [c[0] for c in cursor.description]
    return [dict(zip(names, row)) for row in cursor]


def last_success(db: sqlite3.Connection) -> str | None:
    row = db.execute("SELECT max(finished_at) FROM runs WHERE status = 'ok'").fetchone()
    return row[0]


def rows(db: sqlite3.Connection, where: str, values: tuple = ()) -> list:
    cursor = db.execute(f"SELECT * FROM offers WHERE {where} ORDER BY id", values)
    names = [c[0] for c in cursor.description]
    return [dict(zip(names, row)) for row in cursor]


# ---------------------------------------------------------------- history

def history(offer: dict, others: list) -> dict | None:
    """Compare with the previous, different and finished offer of the same product.

    `others` are all stored offers with the same shop, product key and conditions. Offers that overlap in
    time (one leaflet replacing another, a reprint) form one period with this offer and are not history.
    No size, no earlier offer or two different earlier prices at once: None.
    """
    if not offer["size"]:
        return None
    start = offer["valid_from"]
    changed = True
    while changed:                      # walk back through everything that overlaps this period
        changed = False
        for other in others:
            if other["valid_from"] < start <= other["valid_to"]:
                start, changed = other["valid_from"], True
    earlier = [o for o in others if o["valid_to"] < start]
    if not earlier:
        return None
    last = max(o["valid_to"] for o in earlier)
    newest = [o for o in earlier if o["valid_to"] == last]
    first = min(o["valid_from"] for o in newest)
    prices = {o["price"] for o in earlier if o["valid_to"] >= first}    # all that ran in that period
    if len(prices) != 1:
        return None
    before = prices.pop()
    direction = "same" if abs(before - offer["price"]) < .005 else "lower" if offer["price"] < before else "higher"
    return {"direction": direction, "previousPrice": before, "previousValidTo": last}


def histories(db: sqlite3.Connection, offers: list) -> dict:
    def same(o: dict) -> tuple:
        return o["shop"], o["product_key"], o["card"], o["coupon"], o["min_pieces"]
    wanted = {same(o) for o in offers}
    groups: dict = {}
    for row in rows(db, "1"):
        if same(row) in wanted:
            groups.setdefault(same(row), []).append(row)
    return {o["id"]: history(o, [r for r in groups.get(same(o), []) if r["id"] != o["id"]]) for o in offers}
