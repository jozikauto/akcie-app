"""Builds app/data/offers.json and rejected.json exactly as contract/FORMAT.md says."""
from __future__ import annotations

import json
import math
import re
from datetime import date

from . import store
from .config import ALL_SHOPS, GROUPS, Foods
from .sources import cenyslovensko

SOURCE = {"name": "kdejeakcia.sk", "url": "https://kdejeakcia.sk"}
SECOND = {"name": cenyslovensko.NAME, "url": cenyslovensko.URL}


def _plain_number(value):
    return int(value) if isinstance(value, float) and value.is_integer() else value


def _without_repeats(offers: list, today: str) -> list:
    """One leaflet follows another and both hold the same product at the same price: show it once.
    Preferred: valid today, then the later end."""
    best = {}
    for o in offers:
        key = (o["shop"], o["product_key"], o["price"], o["card"], o["coupon"], o["min_pieces"])
        rank = (o["valid_from"] <= today, o["valid_to"], o["valid_from"], o["id"])
        if key not in best or rank > best[key][0]:
            best[key] = (rank, o)
    return sorted((o for _, o in best.values()), key=lambda o: o["id"])


def build(db, today: date, last_update: str, foods: Foods, second: list = (), about: dict | None = None) -> dict:
    """`second` holds ready offers of the second source. Only what the main source does not have is added.
    `about` holds the words of the source about the kind, by offer id. The database does not keep them."""
    day = today.isoformat()
    known = {f.id: f for f in foods}
    current = _without_repeats(store.rows(db, "current = 1 AND valid_to >= ?", (day,)), day)
    past = store.histories(db, current)
    offers = []
    for o in current:
        food_ids = [f for f in o["foods"].split() if f in known]
        if not food_ids:
            continue
        offers.append({
            "id": o["id"], "shop": o["shop"], "name": o["name"], "brand": o["brand"], "size": o["size"],
            "foods": food_ids, "group": known[food_ids[0]].group,
            "price": _plain_number(o["price"]), "originalPrice": _plain_number(o["original_price"]),
            "discountPct": o["discount_pct"],
            "unitPrice": None if o["unit_price"] is None else {"price": _plain_number(o["unit_price"]),
                                                               "per": o["unit_per"]},
            "unitPriceSource": o["unit_source"],
            "validFrom": o["valid_from"], "validTo": o["valid_to"],
            "conditions": {"card": bool(o["card"]), "coupon": bool(o["coupon"]), "minPieces": o["min_pieces"]},
            "history": past[o["id"]], "leafletUrl": o["leaflet_url"], "picture": None,
            "source": SOURCE["name"], "someStores": False, "conditionsSure": False, "about": (about or {}).get(o["id"])})
    later = {"conditionsSure": False, "about": None}      # the second source does not have to give these
    added = [{k: {**later, **o}[k] for k in OFFER_KEYS} for o in cenyslovensko.only_new(list(second), offers) if o["validTo"] >= day]
    offers = sorted(offers + added, key=lambda o: o["id"])
    data = {
        "schemaVersion": 1, "sample": False, "lastUpdate": last_update, "source": SOURCE,
        "sources": [SOURCE, SECOND] if added else [SOURCE],
        "shops": [{"id": s, "name": n, "offerCount": sum(o["shop"] == s for o in offers)} for s, n in ALL_SHOPS.items()],
        "groups": [{"id": g, "name": n} for g, n in GROUPS.items()],
        "foods": [{"id": f.id, "name": f.name, "group": f.group} for f in foods],
        "offers": offers}
    problems = validate(data)
    if problems:
        raise ValueError("export breaks the format: " + "; ".join(problems[:5]))
    return data


def rejected(items: list, generated_at: str) -> dict:
    return {"generatedAt": generated_at, "rejected": [
        {"shop": r.shop, "name": r.name, "brand": r.brand, "size": r.size, "price": r.price, "foods": r.foods,
         "reason": r.reason, "leafletUrl": r.leaflet_url} for r in items]}


def to_text(data: dict) -> str:
    """Valid JSON with one offer on one line, so that git shows readable changes."""
    lists = {k: v for k, v in data.items() if isinstance(v, list)}
    parts = [f" {json.dumps(k)}: {json.dumps(v, ensure_ascii=False)}" for k, v in data.items() if k not in lists]
    for key, items in lists.items():
        rows = ",\n".join("  " + json.dumps(i, ensure_ascii=False, separators=(",", ":"), allow_nan=False) for i in items)
        parts.append(f" {json.dumps(key)}: [\n{rows}\n ]" if items else f" {json.dumps(key)}: []")
    return "{\n" + ",\n".join(parts) + "\n}\n"


OFFER_KEYS = ["id", "shop", "name", "brand", "size", "foods", "group", "price", "originalPrice", "discountPct",
              "unitPrice", "unitPriceSource", "validFrom", "validTo", "conditions", "history", "leafletUrl", "picture",
              "source", "someStores", "conditionsSure", "about"]
PICTURE_PATH = re.compile(r"data/pictures/([a-z0-9-]{1,80})\.webp")


def good_picture(p) -> bool:
    if p is None:
        return True
    if not isinstance(p, dict) or list(p) != ["full", "thumb", "w", "h"]:
        return False
    names = [PICTURE_PATH.fullmatch(v) if isinstance(v, str) else None for v in (p["full"], p["thumb"])]
    return all(names) and names[1][1] == names[0][1] + "-t" and all(type(p[k]) is int and 0 < p[k] <= 720 for k in "wh")


def validate(data: dict) -> list:
    """Checks the promises of FORMAT.md. Returns a list of problems."""
    bad = []
    if list(data) != ["schemaVersion", "sample", "lastUpdate", "source", "sources", "shops", "groups", "foods", "offers"]:
        bad.append("top level keys")
    if not re.fullmatch(r"\d{4}-\d\d-\d\dT\d\d:\d\d:\d\dZ", data["lastUpdate"] or ""):
        bad.append("lastUpdate")
    if [s["id"] for s in data["shops"]] != list(ALL_SHOPS) or [g["id"] for g in data["groups"]] != list(GROUPS):
        bad.append("shops or groups")
    groups = {f["id"]: f["group"] for f in data["foods"]}
    seen = set()

    def is_number(value):
        return isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value)

    for o in data["offers"]:
        def problem(what):
            bad.append(f"{o.get('id')}: {what}")
        if list(o) != OFFER_KEYS:
            problem("keys")
            continue
        if not o["id"] or o["id"] in seen:
            problem("id")
        seen.add(o["id"])
        if o["shop"] not in ALL_SHOPS:
            problem("shop")
        if not isinstance(o["name"], str) or not o["name"].strip():
            problem("name")
        if any(o[k] is not None and (not isinstance(o[k], str) or not o[k].strip()) for k in ("brand", "size", "about")):
            problem("brand, size or about")
        if not o["foods"] or any(f not in groups for f in o["foods"]) or groups.get(o["foods"][0]) != o["group"]:
            problem("foods or group")
        if not is_number(o["price"]) or o["price"] <= 0:
            problem("price")
        if o["originalPrice"] is not None and not o["originalPrice"] > o["price"]:
            problem("originalPrice")
        if type(o["conditionsSure"]) is not bool:
            problem("conditionsSure")
        if o["discountPct"] is not None and not (type(o["discountPct"]) is int and 0 <= o["discountPct"] <= 100):
            problem("discountPct")
        unit = o["unitPrice"]
        if (unit is None) != (o["unitPriceSource"] is None) or o["unitPriceSource"] not in ("source", "calculated", None):
            problem("unitPriceSource")
        if unit is not None and (unit["per"] not in ("kg", "l", "ks") or not is_number(unit["price"]) or unit["price"] <= 0):
            problem("unitPrice")
        if not all(re.fullmatch(r"\d{4}-\d\d-\d\d", o[k]) for k in ("validFrom", "validTo")) or o["validFrom"] > o["validTo"]:
            problem("dates")
        c = o["conditions"]
        if list(c) != ["card", "coupon", "minPieces"] or type(c["card"]) is not bool or type(c["coupon"]) is not bool \
                or not (c["minPieces"] is None or type(c["minPieces"]) is int and c["minPieces"] >= 2):
            problem("conditions")
        h = o["history"]
        if h is not None and (h["direction"] not in ("lower", "higher", "same") or h["previousValidTo"] >= o["validFrom"]):
            problem("history")
        if o["leafletUrl"] is not None and not o["leafletUrl"].startswith("https://"):
            problem("leafletUrl")
        if not good_picture(o["picture"]):
            problem("picture")
        if o["source"] not in [s["name"] for s in data["sources"]] or type(o["someStores"]) is not bool:
            problem("source")
    return bad
