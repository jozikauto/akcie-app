"""Check that an offers file follows contract/FORMAT.md. Used before publishing.

python tools/validate_offers.py [file] [--allow-sample]
Exit code 0: good. 1: something is wrong.
"""
import argparse
import json
import math
import re
import sys
from datetime import date, datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SHOPS = ["lidl", "kaufland", "billa", "coop", "fresh", "tesco", "milk-agro"]
GROUPS = ["ovocie-zelenina", "maso-udeniny", "mliecne-vajcia", "pecivo", "trvanlive", "napoje", "ostatne"]


def text(value):
    return isinstance(value, str) and value.strip() != ""


def money(value):
    return type(value) in (int, float) and math.isfinite(value) and value > 0


def day(value):
    if not (isinstance(value, str) and re.fullmatch(r"\d{4}-\d\d-\d\d", value)):
        return None
    try:
        return date.fromisoformat(value)
    except ValueError:
        return None


def picture_ok(p):
    """null, or an object with two safe paths inside app/ and the size of the full picture."""
    if p is None:
        return True
    if not isinstance(p, dict) or not isinstance(p.get("full"), str) or not isinstance(p.get("thumb"), str):
        return False
    name = re.fullmatch(r"(data/pictures/[a-z0-9-]{1,80})\.webp", p["full"])
    return (name is not None and p["thumb"] == name[1] + "-t.webp"
            and all(type(p.get(side)) is int and 0 < p[side] <= 720 for side in ("w", "h")))


def offer_problems(o, foods):
    if not isinstance(o, dict):
        return ["is not an object"]
    bad = []

    def need(ok, name):
        if not ok:
            bad.append(name)

    need(text(o.get("id")), "id")
    need(o.get("shop") in SHOPS, "shop")
    need(text(o.get("name")), "name")
    for key in ("brand", "size"):
        need(key in o and (o[key] is None or text(o[key])), key)
    own = o.get("foods")
    foods_ok = isinstance(own, list) and own and all(isinstance(f, str) and f in foods for f in own)
    need(foods_ok, "foods")
    need(o.get("group") in GROUPS and (not foods_ok or o["group"] == foods[own[0]]), "group")
    need(money(o.get("price")), "price")
    old = o.get("originalPrice", "missing")
    need(old is None or (money(old) and money(o.get("price")) and old > o["price"]), "originalPrice")
    pct = o.get("discountPct", "missing")
    need(pct is None or (type(pct) is int and 0 <= pct <= 100), "discountPct")
    unit = o.get("unitPrice", "missing")
    source = o.get("unitPriceSource", "missing")
    if unit is None:
        need(source is None, "unitPriceSource")
    else:
        need(isinstance(unit, dict) and money(unit.get("price")) and unit.get("per") in ("kg", "l", "ks"), "unitPrice")
        need(source in ("source", "calculated"), "unitPriceSource")
    start, end = day(o.get("validFrom")), day(o.get("validTo"))
    need(start and end and start <= end, "validFrom/validTo")
    c = o.get("conditions")
    need(isinstance(c, dict) and type(c.get("card")) is bool and type(c.get("coupon")) is bool
         and "minPieces" in c
         and (c["minPieces"] is None or (type(c["minPieces"]) is int and c["minPieces"] >= 2)), "conditions")
    h = o.get("history", "missing")
    need(h is None or (isinstance(h, dict) and h.get("direction") in ("lower", "higher", "same")
                       and money(h.get("previousPrice")) and day(h.get("previousValidTo"))), "history")
    link = o.get("leafletUrl", "missing")
    need(link is None or (isinstance(link, str) and re.match(r"https://[^\s/]", link)), "leafletUrl")
    need(text(o.get("source")), "source")
    need(type(o.get("someStores")) is bool, "someStores")
    need(type(o.get("conditionsSure")) is bool, "conditionsSure")
    need(o.get("about") is None or text(o["about"]), "about")
    need(picture_ok(o.get("picture")), "picture")  # files made before pictures existed do not have the key
    return bad


def problems(data, allow_sample=False):
    if not isinstance(data, dict):
        return ["The file is not a JSON object."]
    out = []
    if data.get("schemaVersion") != 1:
        out.append("schemaVersion is not 1.")
    if data.get("sample") is not False and not (allow_sample and data.get("sample") is True):
        out.append("This is sample data, not real data.")
    try:
        if not data["lastUpdate"].endswith("Z"):
            raise ValueError
        datetime.fromisoformat(data["lastUpdate"])
    except (KeyError, AttributeError, TypeError, ValueError):
        out.append("lastUpdate is not a UTC time.")
    source = data.get("source")
    if not (isinstance(source, dict) and text(source.get("name")) and str(source.get("url")).startswith("https://")):
        out.append("source is wrong.")

    sources = data.get("sources")
    if not (isinstance(sources, list) and sources and sources[0] == source
            and all(isinstance(s, dict) and text(s.get("name")) and str(s.get("url")).startswith("https://") for s in sources)):
        out.append("sources are wrong.")

    lists = {}
    for key in ("shops", "groups", "foods", "offers"):
        value = data.get(key)
        if not (isinstance(value, list) and all(isinstance(x, dict) for x in value)):
            out.append(f"{key} is not a list of objects.")
            value = []
        lists[key] = value
    if [s.get("id") for s in lists["shops"]] != SHOPS:
        out.append("shops are not the 7 expected shops in order.")
    if [g.get("id") for g in lists["groups"]] != GROUPS:
        out.append("groups are not the 7 expected groups in order.")
    foods = {}
    for f in lists["foods"]:
        if text(f.get("id")) and text(f.get("name")) and f.get("group") in GROUPS and f["id"] not in foods:
            foods[f["id"]] = f["group"]
        else:
            out.append(f"food {f.get('id')!r} is wrong or appears twice.")
    if not lists["offers"]:
        out.append("There are no offers.")
    seen = set()
    for i, o in enumerate(lists["offers"]):
        bad = offer_problems(o, foods)
        if text(o.get("id")):
            if o["id"] in seen:
                bad.append("id appears twice")
            seen.add(o["id"])
        if bad:
            out.append(f"offer {i + 1} ({o.get('id')!r}): {', '.join(bad)}")
    for s in lists["shops"]:
        real = sum(o.get("shop") == s.get("id") for o in lists["offers"])
        if s.get("offerCount") != real:
            out.append(f"offerCount of {s.get('id')!r} is {s.get('offerCount')!r}, but there are {real} offers.")
    return out


def main():
    parser = argparse.ArgumentParser(description="Check an offers file.")
    parser.add_argument("file", nargs="?", default=str(ROOT / "app/data/offers.json"))
    parser.add_argument("--allow-sample", action="store_true")
    args = parser.parse_args()
    try:
        data = json.loads(Path(args.file).read_text(encoding="utf-8"))
    except (OSError, ValueError, RecursionError) as error:
        print(f"Cannot read {args.file}: {error}")
        return 1
    found = problems(data, args.allow_sample)
    for line in found[:30]:
        print(ascii(line)[1:-1])
    if found:
        print(f"{len(found)} problem(s) found.")
        return 1
    pictures = sum(o.get("picture") is not None for o in data["offers"])
    print(f"Good: {len(data['offers'])} offers, {pictures} with a picture.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
