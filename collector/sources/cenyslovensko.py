"""cenyslovensko.sk, the price comparison site of the Slovak Ministry of Finance (second source).

Only the public list of today's discounted products is read, about five small pages. Shops report these prices
themselves, by law. The same manners as for the main source: one request after another, an honest User-Agent, no
redirects, and a stop at once on 403, 429 or an answer that is not JSON. Nothing here tries to get around a block.

The source says nothing about loyalty cards and gives a price for every single branch. So the most common price
of a chain is used, and an offer that holds only in a smaller part of its branches is marked `someStores`.
One record can hold prices of SEVERAL chains (the same bar code), and its `companyId` names only one of them. The
chain of a price is therefore read from the branch id, "<branch>_<company>", and never from the record.
"""
from __future__ import annotations

import hashlib
import json
import logging
import math
import re
import time
from collections import Counter
from datetime import date, timedelta
from pathlib import Path

from ..util import atomic_write_text, fold
from .kdejeakcia import MIN_INTERVAL, _http_get

log = logging.getLogger("collector")

NAME, URL = "cenyslovensko.sk", "https://www.cenyslovensko.sk"
API = "https://api.cenyslovensko.sk/api/product-prices/current-day?onlyPromo=true&size={size}&page={page}"
SIZE, MAX_PAGES = 50, 20
COMPANIES = {"31321828": "tesco", "31347037": "billa", "35793783": "lidl", "36183181": "fresh", "35790164": "kaufland"}
MOST = .6               # an offer in fewer than this part of the chain's branches is "only in some shops"
MAX_DAYS = 200          # longer "discounts" are ordinary prices

# product type of the source -> (food id, name used when the shop's own name is full of short forms)
TYPES = {
    "a": ("chlieb", "Chlieb pšenično-ražný"), "b": ("chlieb", "Chlieb bezlepkový"), "c": ("rozky", "Rožok"),
    "d": ("rozky", "Rožok grahamový"), "e": ("polohruba-muka", "Múka polohrubá"), "f": ("hruba-muka", "Múka hrubá"),
    "g": ("hladka-muka", "Múka hladká"), "h": ("krkovicka", "Bravčová krkovička"), "i": ("bravcove-kare", "Bravčové karé"),
    "j": ("bravcove-plece", "Bravčové plece"), "k": ("bravcove-stehno", "Bravčové stehno"),
    "l": ("hovadzie-maso", "Hovädzie plece"), "m": ("hovadzie-maso", "Hovädzí krk"),
    "n": ("hovadzie-maso", "Hovädzie stehno"), "o": ("hovadzie-maso", "Hovädzie rebro"), "p": ("kura", "Kurča celé"),
    "q": ("kuracie-stehna", "Kuracie štvrte"), "r": ("kuracie-prsia", "Kuracie prsné rezne"),
    "s": ("kuracie-stehna", "Kuracie stehenné rezne"), "t": ("mlieko", "Mlieko do 0,5 % tuku"),
    "u": ("mlieko", "Mlieko polotučné"), "v": ("mlieko", "Mlieko bezlaktózové"), "w": ("mlieko", "Mlieko plnotučné"),
    "x": ("mlieko", "Mlieko bezlaktózové"), "y": ("eidam", "Syr eidam 30 %"), "z": ("eidam", "Syr eidam 45 %"),
    "aa": ("eidam", "Syr eidam plátky 30 %"), "ab": ("eidam", "Syr eidam plátky 45 %"), "ac": ("maslo", "Maslo"),
    "ad": ("maslo", "Maslo bezlaktózové"), "ae": ("vajcia", "Vajcia podstielkové"), "af": ("vajcia", "Vajcia z voľného výbehu"),
    "ag": ("jablka", "Jablká červené"), "ah": ("jablka", "Jablká zelené"), "ai": ("zemiaky", "Zemiaky"),
    "aj": ("krystalovy-cukor", "Cukor kryštálový"), "ak": ("praskovy-cukor", "Cukor práškový"),
    "al": ("sosovica", "Šošovica zelená"), "am": ("fazula", "Fazuľa strakatá"), "an": ("ryza", "Ryža guľatozrnná"),
    "ao": ("cestoviny", "Kolienka vaječné"), "ap": ("cestoviny", "Kolienka bezvaječné"),
    "aq": ("cestoviny", "Kolienka bezlepkové"), "ar": ("cestoviny", "Niťovky vaječné"),
    "as": ("cestoviny", "Niťovky bezvaječné"), "at": ("cestoviny", "Niťovky bezlepkové"),
    "au": ("cestoviny", "Špagety vaječné"), "av": ("cestoviny", "Špagety bezvaječné"),
    "aw": ("cestoviny", "Špagety bezlepkové"), "ax": ("cibula", "Cibuľa žltá"), "ay": ("cibula", "Cibuľa biela"),
    "az": ("cibula", "Cibuľa červená"), "bb": ("mrkva", "Mrkva"), "bc": ("mrkva", "Mrkva balená"),
    "bd": ("mrkva", "Mrkva s vňaťou"), "be": ("zeler", "Zeler"), "bi": ("citrony", "Citróny"), "bj": ("banany", "Banány"),
    "bk": ("slnecnicovy-olej", "Slnečnicový olej"), "bl": ("olej", "Repkový olej"), "bm": ("jogurt", "Jogurt biely"),
    "bn": ("jogurt", "Jogurt bezlaktózový"), "bp": ("kysla-smotana", "Smotana kyslá"),
    "bq": ("kysla-smotana", "Smotana kyslá bezlaktózová"), "bs": ("smotana-na-slahanie", "Smotana na šľahanie"),
    "bt": ("smotana-na-slahanie", "Smotana na šľahanie bezlaktózová"), "bv": ("ovsene-vlocky", "Ovsené vločky jemné"),
    "bw": ("ovsene-vlocky", "Ovsené vločky hrubé"), "bx": ("ovsene-vlocky", "Ovsené vločky výberové"),
    "by": ("ovsene-vlocky", "Ovsené vločky bezlepkové"), "ce": ("salama", "Saláma Nitran"),
    "cf": ("salama", "Malokarpatská saláma"), "cg": ("sunka", "Šunka z kuracieho mäsa"),
    "ch": ("sunka", "Šunka z morčacieho mäsa"), "ci": ("sunka", "Šunka"),
}
BASE = {"kg": ("kg", 1), "g": ("kg", 1000), "l": ("l", 1), "ml": ("l", 1000), "ks": ("ks", 1)}


def fetch(get=_http_get, sleep=time.sleep) -> list:
    """All records of today's discounted products. Any trouble raises: half a list is never used."""
    records = []
    for page in range(MAX_PAGES):
        if page:
            sleep(MIN_INTERVAL)
        data = json.loads(get(API.format(size=SIZE, page=page)).decode("utf-8"))
        content, count = data.get("content"), data.get("count")
        if not isinstance(content, list) or type(count) is not int:
            raise ValueError("unexpected answer")
        records += content
        if len(records) >= count or not content:
            if len(records) < count * .9:
                raise ValueError("incomplete answer")
            return records
    raise ValueError("too many pages")


def load(folder: Path, offline: bool = False) -> list:
    """Fetches and saves the answer, or only reads the saved one."""
    saved = Path(folder) / "cenyslovensko.json"
    if offline:
        return json.loads(saved.read_text("utf-8"))
    records = fetch()
    atomic_write_text(saved, json.dumps(records, ensure_ascii=False))
    return records


def _money(value) -> float | None:
    good = isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value) and .01 <= value < 1000
    return round(float(value), 2) if good else None


def _day(value) -> str | None:
    try:
        return date.fromisoformat(str(value)[:10]).isoformat()
    except ValueError:
        return None


def _name(text: object, plain: str) -> tuple:
    """(name, brand). A name in capitals becomes ordinary text. One with short forms is replaced by the plain
    name of the food, and the shop's own wording stays beside it, so that he can find it on the shelf."""
    text = re.sub(r"[\x00-\x1f\x7f]", " ", text) if isinstance(text, str) else ""
    text = re.sub(r"\s+", " ", text).strip(" .,-")[:90]
    if not text:
        return plain, None
    letters = [c for c in text if c.isalpha()]
    if sum(c.isupper() for c in letters) > len(letters) * .6:
        text = text[:1].upper() + text[1:].lower()
    if re.search(r"[^\W\d]\.(?=\s|\S)", text) or re.match(r"(?:TS|ZLT|MPC|CS)\b", text, re.I) or fold(plain)[:4] not in fold(text):
        return plain, text
    return text, None


def _size(amount: float, unit: str) -> str:
    if unit in ("kg", "l") and amount < 1:
        amount, unit = amount * 1000, {"kg": "g", "l": "ml"}[unit]
    elif unit in ("g", "ml") and amount >= 1000:
        amount, unit = amount / 1000, {"g": "kg", "ml": "l"}[unit]
    return f"{round(amount, 3):g} {unit}".replace(".", ",")


def _by_shop(prices: object) -> dict:
    """shop -> {branch id: price row}"""
    result: dict = {}
    for row in prices if isinstance(prices, list) else []:
        branch = row.get("branchId") if isinstance(row, dict) else None
        shop = COMPANIES.get(branch.rpartition("_")[2]) if isinstance(branch, str) else None
        if shop:
            result.setdefault(shop, {}).setdefault(branch, row)
    return result


def _offer(record: dict, shop: str, rows: list, today: date, groups: dict) -> tuple | None:
    """(number of branches, offer) or None when the record is not a sound offer for today."""
    day, details = today.isoformat(), record["productDetails"]
    food, plain = TYPES.get(details["productType"], (None, None))
    reported = _day(record["reportDate"])
    if food not in groups or not reported or reported < (today - timedelta(2)).isoformat():
        return None
    kinds: Counter = Counter()
    for p in rows:
        now, before = _money(p.get("promoPrice")), _money(p.get("price"))
        start, end = _day(p.get("promoFrom")), _day(p.get("promoTo"))
        if now and before and now < before and start and end and start <= day <= end:
            kinds[now, before, start, end] += 1
    if not kinds:
        return None
    (now, before, start, end), count = max(kinds.items(), key=lambda kind: (kind[1], kind[0]))
    amount, unit = details["packageSize"], details["unit"]
    if (date.fromisoformat(end) - date.fromisoformat(start)).days > MAX_DAYS or now < before * .2 \
            or unit not in BASE or not isinstance(amount, (int, float)) or not 0 < amount < 100_000:
        return None
    per, parts = BASE[unit]
    stated = {_money(p.get("unitPrice")) for p in rows if _money(p.get("promoPrice")) == now}
    each = round(now / (amount / parts), 2)
    sure = any(s and abs(s - each) <= max(.02, each * .03) for s in stated)
    name, brand = _name(details.get("productName"), plain)
    mark = hashlib.sha256(f"{record['productKey']}|{now}|{start}|{end}".encode()).hexdigest()[:12]
    return count, {
        "id": f"cs-{shop}-{mark}", "shop": shop, "name": name, "brand": brand, "size": _size(amount, unit),
        "foods": [food], "group": groups[food], "price": now, "originalPrice": before,
        "discountPct": round((1 - now / before) * 100) or None,
        "unitPrice": {"price": each, "per": per} if sure else None, "unitPriceSource": "source" if sure else None,
        "validFrom": start, "validTo": end, "conditions": {"card": False, "coupon": False, "minPieces": None},
        "history": None, "leafletUrl": None, "picture": None}


def offers(records: list, today: date, groups: dict) -> list:
    """Offers in the shape of contract/FORMAT.md. `groups` maps food id -> group."""
    branches: dict = {}
    found = []
    for record in records:
        try:
            for shop, rows in _by_shop(record["prices"]).items():
                branches.setdefault(shop, set()).update(rows)
                offer = _offer(record, shop, list(rows.values()), today, groups)
                if offer:
                    found.append(offer)
        except (KeyError, TypeError, ValueError, AttributeError) as error:
            log.debug("%s: record skipped: %r", NAME, error)
    best: dict = {}
    for count, offer in found:          # the same meat in several packings is one offer for him
        offer["source"], offer["someStores"] = NAME, count < len(branches[offer["shop"]]) * MOST
        unit = offer["unitPrice"] or {}
        key = offer["shop"], offer["foods"][0], offer["price"], unit.get("price"), offer["size"], offer["validTo"]
        if key not in best or (count, offer["id"]) > (best[key][0], best[key][1]["id"]):
            best[key] = count, offer
    return sorted((offer for _, offer in best.values()), key=lambda o: o["id"])


def only_new(extra: list, main: list) -> list:
    """Without what the main source already has: same shop, food and price at the same time. The main one stays,
    because it knows the conditions and has the picture from the leaflet."""
    have: dict = {}
    for o in main:
        for food in o["foods"]:
            have.setdefault((o["shop"], food, round(o["price"], 2)), []).append(o)
    return [e for e in extra if not any(o["validFrom"] <= e["validTo"] and e["validFrom"] <= o["validTo"]
                                        for o in have.get((e["shop"], e["foods"][0], round(e["price"], 2)), []))]
