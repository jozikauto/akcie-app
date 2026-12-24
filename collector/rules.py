"""Turns raw offers into checked ones: which food it is, a readable name, dates, price, unit price.

Everything doubtful is rejected with a short reason code. Prices are never changed.
"""
from __future__ import annotations

import hashlib
import math
import re
from collections import defaultdict
from dataclasses import dataclass, field, replace
from datetime import date, timedelta
from urllib.parse import urlsplit

from . import config
from .parse_text import clean, read, stated_prices
from .util import fold


@dataclass
class Offer:
    id: str
    shop: str
    name: str
    brand: str | None
    size: str | None
    key: str                    # shop-independent product key for duplicates and history
    foods: list
    price: float
    original_price: float | None
    discount_pct: int | None
    unit_price: float | None
    unit_per: str | None
    unit_source: str | None
    valid_from: str
    valid_to: str
    card: bool
    coupon: bool
    min_pieces: int | None
    leaflet_url: str | None
    about: str | None = None    # what the description says about the kind; only for filters and search


@dataclass
class Rejected:
    shop: str
    name: str
    brand: str | None
    size: str | None
    price: float | None
    foods: list                 # the pages it was found under
    reason: str
    leaflet_url: str | None


@dataclass
class Item:
    """One raw offer, cleaned, with all the pages it was found under."""
    shop: str
    name: str
    brand: str | None
    description: str
    unit: str
    price: float | None
    original: float | None
    unit_price: float | None
    unit_per: str | None
    valid_from: str
    valid_to: str
    url: str | None
    slugs: list = field(default_factory=list)
    twin: str = ""              # "low" or "high" when one leaflet picture has two prices


def _money(value: object) -> float | None:
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
        return None
    return value


def _url(value: object) -> str | None:
    if not isinstance(value, str) or len(value) > 400 or re.search(r"[\s<>\"'\\]", value):
        return None
    try:
        parts = urlsplit(value)
    except ValueError:
        return None
    good = parts.scheme == "https" and (parts.hostname or "") in ("kdejeakcia.sk", "www.kdejeakcia.sk")
    return value if good and "@" not in parts.netloc else None


def collect(raws: list) -> list:
    """Clean the texts, keep the known shops and fold the same offer from several pages into one item."""
    items: dict = {}
    for raw in raws:
        shop = raw.shop if isinstance(raw.shop, str) else ""
        if shop not in config.ALL_SHOPS:
            continue
        name = clean(raw.name)[:140].strip("*• ")
        item = Item(shop, name, clean(raw.brand)[:60] or None, clean(raw.description)[:600], clean(raw.unit)[:80],
                    _money(raw.price), _money(raw.original_price), _money(raw.unit_price),
                    raw.unit_price_per if raw.unit_price_per in ("kg", "l", "ks") else None,
                    clean(raw.valid_from)[:10], clean(raw.valid_to)[:10], _url(raw.leaflet_url))
        identity = (shop, item.name, item.brand, item.description, item.unit, item.price, item.valid_from,
                    item.valid_to, item.url)
        items.setdefault(identity, item).slugs.append(raw.slug)
    result = list(items.values())
    pairs = defaultdict(list)
    for item in result:
        if item.url and "#" in item.url and item.price:
            pairs[item.shop, item.url, fold(item.name), fold(item.unit),
                  fold(_VAGUE.sub("", item.description)).strip(" ·")].append(item)
    for same in pairs.values():
        prices = {i.price for i in same}
        if len(prices) > 1:
            for item in same:
                item.twin = "low" if item.price < max(prices) else "high"
    return result


# ---------------------------------------------------------------- which food is it

def _head(description: str) -> str:
    text = stated_prices(description)[1]
    text = re.split(r"(?:v akciovej |v )ponuke aj", text, flags=re.I)[0]
    return " · ".join(text.split(" · ")[:3])[:160]


def find_foods(name: str, brand: str | None, description: str, foods: config.Foods) -> tuple[list, bool, set]:
    """(food ids, found in the description only, food ids whose stop words spoke against it)."""
    plain_name, plain_text = fold(name), fold(description)
    head = fold(_head(description))
    whole = f"{plain_name} · {fold(brand)} · {plain_text}"
    in_name = [f for f in foods if f.match.search(plain_name)]
    candidates = in_name or [f for f in foods if f.match.search(head)]
    found, against = [], set()
    for food in candidates:
        if food.never and food.never.search(whole):
            against.add(food.id)
        elif food.need is None or food.need.search(whole):
            found.append(food.id)
    return found, not in_name, against


_VAGUE = re.compile(r"\b(?:rôzne druhy|vybrané druhy|viac druhov|(?:\d|dva|tri) druhy|vo vybraných predajniach|ilustračné foto|"
                    r"tradičná kvalita|dobrá cena|pultový predaj|do vypredania zásob|najnižšia cena[^·]*)\b\*?", re.I)
_SIZE_TEXT = re.compile(r"\(?(?:pevný podiel )?(?:\bod \d+(?:[.,]\d+)?\s*(?:g|ml) do |\bod |\bcca )?(?:\d+\s*[x×]\s*)?\d+(?:[.,]\d+)?\s*(?:-|/|do)?\s*(?:\d+(?:[.,]\d+)?)?\s*"
                        r"(?:kg|g|ml|l|ks|kusov|bal\.?)(?:\b|(?=\s|$))\)?", re.I)


_NOT_KIND = re.compile(r"€|\bcena|kupon|clubcard|zaloh|zlav|pochadza|vyroben|podiel|foto|zasob|kupte|zaplat|kvalita|vyhodn|akci|\blp\b")


def about(description: str) -> str | None:
    """The part of the description that says which kind it is ('plnotučné 3,5 %'): no prices, sizes or slogans."""
    text = re.split(r"(?:v akciovej |v )ponuke aj", stated_prices(description)[1], flags=re.I)[0]
    parts = []
    for part in text.split(" · "):
        part = re.sub(r"\s+", " ", _SIZE_TEXT.sub(" ", _VAGUE.sub(" ", part))).strip(" ,.·-+*()")
        if re.search(r"[^\W\d]{2}|%", part) and not _NOT_KIND.search(fold(part)):
            parts.append(part)
    return " · ".join(parts)[:160].strip(" ·,") or None


def display_name(name: str, brand: str | None, description: str, food_ids: list, foods: config.Foods) -> str | None:
    """A name with the food word in it, made only from words of the source. None if there is no such text."""
    chosen = [foods.get(i) for i in food_ids]
    for part in re.split(r" · |, (?!\d)", _head(description)):
        if any(f.match.search(fold(part)) for f in chosen):
            part = _VAGUE.sub(" ", part)
            part = re.sub(r"\b\d\.(?=\s|$)", " ", _SIZE_TEXT.sub(" ", part))
            part = re.sub(r"\s+", " ", part).strip(" ,.·-+*()")
            if not part or not any(f.match.search(fold(part)) for f in chosen):
                continue
            text = part[0].upper() + part[1:]
            # a shop's slogan in the name field adds nothing
            if name and fold(name) not in fold(text) and not _VAGUE.fullmatch(name):
                text = f"{text} {name}"
            return text[:120]
    return None


def _complete(name: str, description: str, food_ids: list, foods: config.Foods) -> str:
    """Names that say only the brand or half of it: 'Budiš' + 'minerálna voda', 'Rajo smotana' + 'kyslá, 14 %'."""
    for food in (foods.get(i) for i in food_ids):
        if food.word is None:
            continue
        if food.word.search(fold(name)):
            break
        for part in _head(description).split(" · "):
            found = food.word.search(fold(part))
            if not found:
                continue
            if food.match.search(fold(part)):
                return display_name(name, None, part, [food.id], foods) or name
            text = re.sub(r"\s+", " ", _SIZE_TEXT.sub(" ", _VAGUE.sub(" ", part))).strip(" ,.-+*()")
            return f"{name}, {text}" if 0 < len(text) <= 50 else name
    return name


def _qualify(name: str, description: str) -> str:
    """'Bravčové plece' + 'údené rolované' must not look like fresh meat."""
    word = re.search(r"\b[uú]den\w+", description, re.I)
    if word and "uden" not in fold(name):
        return f"{name}, {word[0].lower()}"
    return name


# ---------------------------------------------------------------- one item

def product_key(name: str, brand: str | None, size: str | None) -> str:
    words = re.findall(r"[a-z0-9]+", f"{fold(name)} {fold(brand)}")
    return " ".join(sorted(set(words))) + "|" + fold(size).replace(" ", "")


def offer_id(shop: str, key: str, price: float, valid_from: str, valid_to: str, flags: str) -> str:
    text = "|".join((shop, key, f"{price:.3f}", valid_from, valid_to, flags))
    return shop[0] + hashlib.sha256(text.encode()).hexdigest()[:13]


def _dates(item: Item, today: date) -> bool:
    if not all(re.fullmatch(r"\d{4}-\d\d-\d\d", d) for d in (item.valid_from, item.valid_to)):
        return False
    try:
        start, end = date.fromisoformat(item.valid_from), date.fromisoformat(item.valid_to)
    except ValueError:
        return False
    return start <= end and end - start <= timedelta(config.MAX_DAYS) and start <= today + timedelta(60)


def check(item: Item, today: date, foods: config.Foods, ask_ai=None) -> Offer | Rejected | None:
    """None means simply over (validTo in the past), which is not worth a report."""
    def reject(reason: str, size: str | None = None) -> Rejected:
        return Rejected(item.shop, item.name, item.brand, size, item.price, sorted(set(item.slugs)), reason, item.url)

    if item.price is None or item.price <= 0:
        return reject("bad-price")
    if not _dates(item, today):
        return reject("bad-date")
    if date.fromisoformat(item.valid_to) < today:
        return None
    everything = f"{fold(item.name)} · {fold(item.brand)} · {fold(item.description)}"
    if foods.nonfood.search(everything):
        return reject("not-food")
    if foods.gift.search(everything):
        return reject("gift-set")
    found, from_description, against = find_foods(item.name, item.brand, item.description, foods)
    if not found and ask_ai:
        for slug in item.slugs:
            if slug not in against and ask_ai(item, slug):
                found.append(slug)
                from_description = False        # keep the source's own name
    if not found:
        return reject("wrong-category")
    name = item.name
    if from_description:
        name = display_name(item.name, item.brand, item.description, found, foods) or ""
    else:
        name = _complete(name, item.description, found, foods)
    if len(fold(name)) < 2:
        return reject("no-name")
    if "udene-maso" in found:
        name = _qualify(name, item.description)
    name = name[0].upper() + name[1:]

    seen = read(item.name, item.description, item.unit, item.price, item.unit_price, item.unit_per)
    if seen.problem:
        return reject(seen.problem, seen.size)
    if item.twin == "low" and not (seen.card or seen.coupon):
        if item.shop in config.CARD_TWIN_SHOPS:
            seen.card = True
        else:
            return reject("unclear-condition", seen.size)

    # A price far outside of what the food can cost is a misread price or a wrong product.
    if seen.per in ("kg", "l"):
        fitting = [i for i in found if foods.get(i).low <= seen.unit_price <= foods.get(i).high]
        if not fitting:
            return reject("price-outlier", seen.size)
        found = fitting
    if item.price > 60 or (item.original and item.original > item.price * 7):
        return reject("price-outlier", seen.size)

    original = item.original if item.original and item.original > item.price else None
    discount = round((1 - item.price / original) * 100) if original else None
    key = product_key(name, item.brand, seen.size)
    flags = f"{int(seen.card)}{int(seen.coupon)}{seen.min_pieces or 0}"
    return Offer(offer_id(item.shop, key, item.price, item.valid_from, item.valid_to, flags), item.shop, name,
                 item.brand, seen.size, key, found, item.price, original, discount, seen.unit_price, seen.per,
                 seen.unit_source, item.valid_from, item.valid_to, seen.card, seen.coupon, seen.min_pieces, item.url,
                 about(item.description))


# ---------------------------------------------------------------- all items

def _same_product(a: Offer, b: Offer) -> bool:
    if a.key == b.key:
        return True
    words_a, size_a = a.key.split("|", 1)
    words_b, size_b = b.key.split("|", 1)
    one, two = set(words_a.split()), set(words_b.split())
    return bool(size_a) and size_a == size_b and (one <= two or two <= one) and bool(set(a.foods) & set(b.foods)) \
        and (a.original_price == b.original_price or not a.original_price or not b.original_price)


def merge(offers: list, foods: config.Foods) -> list:
    """The same offer printed on two leaflet pages, or found under several foods, becomes one."""
    order = {f.id: n for n, f in enumerate(foods)}
    groups = defaultdict(list)
    for offer in sorted(offers, key=lambda o: (-len(o.key), o.id, o.leaflet_url or "")):
        flags = (offer.shop, offer.price, offer.valid_from, offer.valid_to, offer.card, offer.coupon, offer.min_pieces)
        for kept in groups[flags]:
            if _same_product(kept, offer):
                kept.foods = sorted(set(kept.foods) | set(offer.foods), key=order.get)
                for name in ("original_price", "discount_pct", "leaflet_url", "brand"):
                    if getattr(kept, name) is None:
                        setattr(kept, name, getattr(offer, name))
                if offer.about and offer.about not in (kept.about or ""):
                    kept.about = f"{kept.about} · {offer.about}" if kept.about else offer.about
                if kept.unit_price is None or (kept.unit_per == offer.unit_per and offer.unit_price > kept.unit_price):
                    kept.unit_price, kept.unit_per, kept.unit_source = offer.unit_price, offer.unit_per, offer.unit_source
                break
        else:
            groups[flags].append(replace(offer, foods=list(offer.foods)))
    return sorted((o for group in groups.values() for o in group), key=lambda o: o.id)


def process(raws: list, today: date, foods: config.Foods, ask_ai=None) -> tuple[list, list]:
    good, bad = [], []
    for item in collect(raws):
        result = check(item, today, foods, ask_ai)
        if isinstance(result, Offer):
            good.append(result)
        elif result is not None:
            bad.append(result)
    unique = {}
    for r in bad:
        unique.setdefault((r.shop, r.name, r.brand, r.size, r.price, r.reason), r)
    bad = sorted(unique.values(), key=lambda r: (r.reason, r.shop, fold(r.name), r.price or 0, fold(r.size)))
    return merge(good, foods), bad
