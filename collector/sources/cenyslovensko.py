"""cenyslovensko.sk, the price comparison site of the Slovak Ministry of Finance (second source).

Only the public list of today's discounted products is read, about five small pages. Shops report these prices
themselves, by law. The same manners as for the main source: one request after another, an honest User-Agent, no
redirects, and a stop at once on 403, 429 or an answer that is not JSON. Nothing here tries to get around a block.

The source says nothing about loyalty cards and gives a price for every single branch. So the most common price
of a chain is used, and an offer that holds only in a smaller part of its branches is marked `someStores`. One in
just a handful of branches is left out. So is a price that is no reduction in most branches: Tesco often reports the
ordinary price as a "promo" everywhere and only its small shops are a few cents dearer.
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
FEWEST = .05            # in fewer than this part it is left out: he would only travel in vain
MAX_DAYS = 200          # longer "discounts" are ordinary prices

# product type of the source -> (food id, name used when the shop's own name is full of short forms)
TYPES = {
    "a": ("chlieb", "Chlieb pšenično-ražný"), "b": ("chlieb", "Chlieb bezlepkový"), "c": ("rozky", "Rožok"),
    "d": ("rozky", "Rožok grahamový"), "e": ("polohruba-muka", "Polohrubá múka"), "f": ("hruba-muka", "Hrubá múka"),
    "g": ("hladka-muka", "Hladká múka"), "h": ("krkovicka", "Bravčová krkovička"), "i": ("bravcove-kare", "Bravčové karé"),
    "j": ("bravcove-plece", "Bravčové plece"), "k": ("bravcove-stehno", "Bravčové stehno"),
    "l": ("hovadzie-maso", "Hovädzie plece"), "m": ("hovadzie-maso", "Hovädzí krk"),
    "n": ("hovadzie-maso", "Hovädzie stehno"), "o": ("hovadzie-maso", "Hovädzie rebro"), "p": ("kura", "Celé kurča"),
    "q": ("kuracie-stehna", "Kuracie štvrte"), "r": ("kuracie-prsia", "Kuracie prsné rezne"),
    "s": ("kuracie-stehna", "Kuracie stehenné rezne"), "t": ("mlieko", "Mlieko do 0,5 % tuku"),
    "u": ("mlieko", "Mlieko polotučné"), "v": ("mlieko", "Mlieko bezlaktózové"), "w": ("mlieko", "Mlieko plnotučné"),
    "x": ("mlieko", "Mlieko bezlaktózové"), "y": ("eidam", "Syr eidam 30 %"), "z": ("eidam", "Syr eidam 45 %"),
    "aa": ("eidam", "Syr eidam plátky 30 %"), "ab": ("eidam", "Syr eidam plátky 45 %"), "ac": ("maslo", "Maslo"),
    "ad": ("maslo", "Maslo bezlaktózové"), "ae": ("vajcia", "Vajcia podstielkové"), "af": ("vajcia", "Vajcia z voľného výbehu"),
    "ag": ("jablka", "Jablká červené"), "ah": ("jablka", "Jablká zelené"), "ai": ("zemiaky", "Zemiaky"),
    "aj": ("krystalovy-cukor", "Kryštálový cukor"), "ak": ("praskovy-cukor", "Práškový cukor"),
    "al": ("sosovica", "Šošovica zelená"), "am": ("fazula", "Fazuľa strakatá"), "an": ("ryza", "Ryža guľatozrnná"),
    "ao": ("cestoviny", "Kolienka vaječné"), "ap": ("cestoviny", "Kolienka bezvaječné"),
    "aq": ("cestoviny", "Kolienka bezlepkové"), "ar": ("cestoviny", "Niťovky vaječné"),
    "as": ("cestoviny", "Niťovky bezvaječné"), "at": ("cestoviny", "Niťovky bezlepkové"),
    "au": ("cestoviny", "Špagety vaječné"), "av": ("cestoviny", "Špagety bezvaječné"),
    "aw": ("cestoviny", "Špagety bezlepkové"), "ax": ("cibula", "Cibuľa žltá"), "ay": ("cibula", "Cibuľa biela"),
    "az": ("cibula", "Cibuľa červená"), "bb": ("mrkva", "Mrkva"), "bc": ("mrkva", "Mrkva balená"),
    "bd": ("mrkva", "Mrkva s vňaťou"), "be": ("zeler", "Zeler"), "bi": ("citrony", "Citróny"), "bj": ("banany", "Banány"),
    "bk": ("slnecnicovy-olej", "Slnečnicový olej"), "bl": ("olej", "Repkový olej"), "bm": ("jogurt", "Biely jogurt"),
    "bn": ("jogurt", "Bezlaktózový jogurt"), "bp": ("kysla-smotana", "Kyslá smotana"),
    "bq": ("kysla-smotana", "Kyslá smotana bezlaktózová"), "bs": ("smotana-na-slahanie", "Smotana na šľahanie"),
    "bt": ("smotana-na-slahanie", "Smotana na šľahanie bezlaktózová"), "bv": ("ovsene-vlocky", "Ovsené vločky jemné"),
    "bw": ("ovsene-vlocky", "Ovsené vločky hrubé"), "bx": ("ovsene-vlocky", "Ovsené vločky výberové"),
    "by": ("ovsene-vlocky", "Ovsené vločky bezlepkové"), "ce": ("salama", "Saláma Nitran"),
    "cf": ("salama", "Malokarpatská saláma"), "cg": ("sunka", "Šunka z kuracieho mäsa"),
    "ch": ("sunka", "Šunka z morčacieho mäsa"), "ci": ("sunka", "Šunka"),
}
# the general food an offer belongs to as well, as in the main source
ALSO = {"krystalovy-cukor": "cukor", "praskovy-cukor": "cukor", "eidam": "syr", "slnecnicovy-olej": "olej"}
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


# ---------------------------------------------------------------- readable names

# Letters and digits that mean something only to the shop.
_CODES = re.compile(r"^(?:TS|ZLT|MPC|CS|SC|EX)\b\.?|\bTR\. A\b|\b4D\b|\bMB$|-? *\bpult$|\bI{1,3}\.?$", re.I)
_AMOUNT = re.compile(r"(?<![\d.,])(\d+(?:[.,]\d+)?) ?(kg|g|ml|l|ks)\b", re.I)
_WORD = re.compile(r"[^\W\d_]+\.?")
# A name must say what the food is. Otherwise the plain name of the product type is shown.
_FOOD = re.compile(r"chlieb|chleb|rozok|rozky|muka|krkovic|kare\b|plece|pliecko|stehn|hovadz|kurca|kurac|mliek|eidam|maslo|"
                   r"vajcia|jablk|zemiak|cukor|sosovic|fazul|ryza|cestovin|kolienk|nitovk|spaget|cibul|mrkva|zeler|citron|"
                   r"banan|olej|jogurt|smotan|vlocky|salama|sunka")
# Brands and proper names. In a name written all in capitals nothing else shows that they are names.
_PROPER = {fold(w): w for w in (
    "Fresh Vénusz Ribeira Mánya Tesco Mlekovita Rajo Giana Panzani Sweet Family Cessi Tami Zott Hyza Domäsko Evelina "
    "Jonaprince Gala Smeralda Adriana Dublin Dairy Billa Heliol Raciol Koliba Madeta Kukkonia Bape Barilla Ideál Alpro "
    "Meggle Milsy Lipánek Karička Manolita Slovensko UHT FJK SOS").split()}
# Words the shops write without accents, in capitals or in the middle of a name with a capital letter.
_WORDS = {fold(w): w for w in (
    "slnečnicový repkový rastlinný olej šošovica zelená veľkozrnná vločky ovsené jemné hrubé fazuľa farebná strakatá "
    "ryža guľatozrnná cestoviny kolienka niťovky špagety bezvaječné vaječné semolínové bezgluténové múka hladká hrubá "
    "polohrubá zakysaná pšeničná svetlá výberová cukor kryštálový práškový smotana kyslá pochúťková šľahanie trvanlivá trvanlivé "
    "mlieko bezlaktózové jogurt biely gazdovský maslo írske naše tradičné syr eidam plátky údené údený blok vajcia "
    "chlieb tmavý rožok detská šunka kuracia kuracie mäsa mäso stehenné štvrte prsné rezne diely stehná kurča farmárske "
    "bravčové bravčová hovädzie hovädzia hovädzí plece karé krkovička stehno kosti kože guláš kocky zemiaky neskoré jablká "
    "červené mrkva voľná voľné banány saláma na bez").split()}
_WORDS.update({"spaghetti": "špagety", "stehena": "stehná", "vcelku": "v celku", "shaved": "tenko krájaná", "krystal": "kryštálový"})
# Short forms with only one possible meaning beside these foods. Any other short form makes the name doubtful.
_SHORT = {"sos.": "šošovica", "rep.": "repkový", "smot.": "smotana", "poch.": "pochúťková", "pochut.": "pochúťková",
          "kys.": "kyslá", "bezlep.": "bezlepkový", "konz.": "konzumné", "bal.": "balená", "chlad.": "chladené",
          "gazdovs.": "gazdovské", "fareb.": "farebná", "cest.": "cestoviny", "cest": "cestoviny", "cestov.": "cestoviny",
          "kol": "kolienka", "bezvajec.": "bezvaječné", "nevaj.": "bezvaječné", "nevajec.": "bezvaječné", "sem.": "semolínové"}
_PHRASES = ((r"\bzemiak\. pšen\. raž\.?", "zemiakový pšenično-ražný"), (r"\bšľah\. trv\.", "na šľahanie trvanlivá"),
            (r"\bces ?si\b|\bcess i\b", "Cessi"), (r"\bsyr plátky eidam\b", "syr eidam plátky"),
            (r"\b(\d) ?vaj(?:eč|če)n", r"\1-vaječn"), (r"\bchovu M$", "chovu, veľkosť M"),
            (r"\bchute slovenska\b", "Chute Slovenska"), (r"\bzlatý klas\b", "Zlatý klas"), (r"(?<=\w) slovensko$", ", Slovensko"))


def _word(match: re.Match) -> str:
    word = match[0]
    key = fold(word)
    if key in _SHORT:
        return _SHORT[key]
    bare, dot = key.rstrip("."), "." if key.endswith(".") else ""
    if bare in _PROPER and not (bare == "sos" and dot):
        return _PROPER[bare] + dot
    if bare in _WORDS:
        return _WORDS[bare] + dot
    return word.capitalize() if word.isupper() and len(word) > 3 else word


def _name(text: object, plain: str, amount: float = 0, unit: str = "") -> tuple:
    """(name, brand). The shop's name as ordinary text: no codes, no capitals, no size (it is shown beside it).
    A name that still has short forms, or does not say what it is, gives way to the plain name of the food. The
    shop's own wording then stays beside it, so that he can find it on the shelf."""
    text = re.sub(r"[\x00-\x1f\x7f]", " ", text) if isinstance(text, str) else ""
    text = re.sub(r"\s+", " ", text).strip(" ,-")[:90]

    def same_size(match: re.Match) -> str:
        kind, parts = BASE[match[2].lower()]
        mine, my_parts = BASE.get(unit, ("", 1))
        value = float(match[1].replace(",", ".")) / parts
        return " " if kind == mine and abs(value - amount / my_parts) < 1e-6 else match[0]

    text = re.sub(r"(?<=[^\W\d])\.(?=\w)", ". ", text)
    text = re.sub(r"\s+", " ", _AMOUNT.sub(same_size, text)).strip(" ,-")
    for _ in range(2):
        text = _CODES.sub(" ", text).strip(" ,-")
    letters = [c for c in text if c.isalpha()]
    if sum(c.isupper() for c in letters) > len(letters) * .6:
        text = re.sub(r"\bt(?=\d{3}\b)", "T", text.lower())
    text = re.sub(r"\s+", " ", text)
    for pattern, better in _PHRASES:
        text = re.sub(pattern, better, text, flags=re.I)
    text = _WORD.sub(_word, text)
    text = re.sub(r",(?=[^\W\d])", ", ", re.sub(r"(?<=\d)%", " %", text))
    text = re.sub(r"\b(\w{4,}) (?=.*\b\1\b)", "", text)         # "Raciol olej slnečnicový olej"
    text = re.sub(r"\s+", " ", text).strip(" ,-")
    if text.endswith(" ."):
        text = text[:-2]
    if not text:
        return plain, None
    text = text[0].upper() + text[1:]
    if re.search(r"[^\W\d]\.", text) or not _FOOD.search(fold(text)):
        return plain, text.strip(" .")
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
    kinds, usual = Counter(), Counter()
    for p in rows:
        now, before = _money(p.get("promoPrice")), _money(p.get("price"))
        start, end = _day(p.get("promoFrom")), _day(p.get("promoTo"))
        if now and before and start and end and start <= day <= end:
            if now < before:
                kinds[now, before, start, end] += 1
            elif now == before:
                usual[now] += 1
    if not kinds:
        return None
    prices: Counter = Counter()
    for kind, branches in kinds.items():
        prices[kind[0]] += branches
    now, count = max(prices.items(), key=lambda price: (price[1], -price[0]))
    if usual[now] > count:
        return None         # most branches report the same "promo" as their ordinary price
    now, before, start, end = max((k for k in kinds if k[0] == now), key=lambda kind: (kinds[kind], kind))
    amount, unit = details["packageSize"], details["unit"]
    if (date.fromisoformat(end) - date.fromisoformat(start)).days > MAX_DAYS or now < before * .2 \
            or unit not in BASE or not isinstance(amount, (int, float)) or not 0 < amount < 100_000:
        return None
    per, parts = BASE[unit]
    stated = {_money(p.get("unitPrice")) for p in rows if _money(p.get("promoPrice")) == now}
    each = round(now / (amount / parts), 2)
    near = [s for s in stated if s and abs(s - each) <= max(.02, each * .03)]
    name, brand = _name(details.get("productName"), plain, amount, unit)
    foods = [f for f in (food, ALSO.get(food)) if f in groups]
    if food == "mlieko" and "trvanlive-mlieko" in groups and re.search(r"trvanl|\buht\b", fold(details.get("productName"))):
        foods.insert(0, "trvanlive-mlieko")
    mark = hashlib.sha256(f"{record['productKey']}|{now}|{start}|{end}".encode()).hexdigest()[:12]
    return count, {
        "id": f"cs-{shop}-{mark}", "shop": shop, "name": name, "brand": brand, "size": _size(amount, unit),
        "foods": foods, "group": groups[food], "price": now, "originalPrice": before,
        "discountPct": round((1 - now / before) * 100) or None,
        "unitPrice": {"price": min(near, key=lambda s: (abs(s - each), s)), "per": per} if near else None,
        "unitPriceSource": "source" if near else None,
        "validFrom": start, "validTo": end, "conditions": {"card": False, "coupon": False, "minPieces": None},
        "history": None, "leafletUrl": None, "picture": None, "about": plain if plain != name else None}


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
                    found.append((*offer, TYPES[record["productDetails"]["productType"]][1].split()[0]))
        except (KeyError, TypeError, ValueError, AttributeError) as error:
            log.debug("%s: record skipped: %r", NAME, error)
    best: dict = {}
    for count, offer, kind in found:    # the same meat in several packings is one offer for him, spaghetti and
        if count < len(branches[offer["shop"]]) * FEWEST:       # noodles at one price are two (`kind`)
            continue
        offer["source"], offer["someStores"] = NAME, count < len(branches[offer["shop"]]) * MOST
        unit = offer["unitPrice"] or {}
        key = offer["shop"], offer["foods"][-1], kind, offer["price"], unit.get("price"), offer["size"], offer["validTo"]
        if key not in best or (count, offer["id"]) > (best[key][0], best[key][1]["id"]):
            best[key] = count, offer
    return sorted((offer for _, offer in best.values()), key=lambda o: o["id"])


def _covers(main: dict, extra: dict) -> bool:
    """Is it the same offer? The same food at the same price, or the same price per kilogram when one source gives
    100 g and the other 1 kg: always for meat, for other food only when the names agree too."""
    if not (main["shop"] == extra["shop"] and set(main["foods"]) & set(extra["foods"])
            and main["validFrom"] <= extra["validTo"] and extra["validFrom"] <= main["validTo"]):
        return False
    if round(main["price"], 2) == round(extra["price"], 2):
        return True
    one, two = main.get("unitPrice"), extra["unitPrice"]
    if not one or not two or one["per"] != two["per"] or abs(one["price"] - two["price"]) > .005:
        return False
    words = [set(re.findall(r"\w+", fold(o["name"]))) for o in (main, extra)]
    return extra["group"] == "maso-udeniny" or words[0] <= words[1]


def only_new(extra: list, main: list) -> list:
    """Without what the main source already has at the same time. The main one stays, because it knows the
    conditions and has the picture from the leaflet."""
    return [e for e in extra if not any(_covers(o, e) for o in main)]
