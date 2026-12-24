"""Reads sizes, stated unit prices and conditions out of Slovak leaflet text.

Everything works on text the source gave. When two readings disagree the answer is None.
"""
from __future__ import annotations

import math
import re
from dataclasses import dataclass, field

from .util import fold

NUM = r"(?:\d{1,3}(?: \d{3})+(?:[.,]\d+)?|\d+(?:[.,]\d+)?)"
_UNIT = r"kg|g|ml|cl|dl|l|ks|kusov|kusy|kus"
_SCALE = {"kg": ("kg", 1), "g": ("kg", .001), "l": ("l", 1), "dl": ("l", .1), "cl": ("l", .01),
          "ml": ("l", .001), "ks": ("ks", 1), "kus": ("ks", 1), "kusy": ("ks", 1), "kusov": ("ks", 1)}
_WORD_UNIT = {"kus": "ks", "kusy": "ks", "kusov": "ks"}


def number(text: str) -> float:
    return float(text.replace(" ", "").replace(",", "."))


def show(text: str) -> str:
    """Number as text, Slovak decimal comma."""
    value = number(text)
    return f"{value:g}".replace(".", ",") if value < 100000 else text


def clean(text: object) -> str:
    """One line, plain spaces, plain dashes and multiplication signs."""
    if not isinstance(text, str):
        return ""
    text = "".join(c if c.isprintable() or c.isspace() else " " for c in text)
    text = text.replace("\n", " · ").replace("–", "-").replace("—", "-")
    text = re.sub(r"(?<=[^\W\d])·(?=[^\W\d])", "", text)      # "Horal·ky" is a broken hyphen
    return re.sub(r"\s+", " ", text).strip(" ·")


# ---------------------------------------------------------------- stated unit prices

@dataclass
class Stated:
    value: float            # euros for one kg, l or ks
    per: str
    slack: float            # rounding error of the printed number, already scaled
    tag: str = ""           # "card", "coupon", "normal" or ""
    drained: bool = False   # for the drained weight ("pevný podiel", "/PP")
    range: bool = False     # one end of "od .. do .."


_TAG = r"(?:KC|BC|LP|A)"
_HEAD = re.compile(
    rf"(?<![\d,.x×/])\s*\(?=?\s*(?P<amount>0,1|100|10|1)\s?(?P<unit>kg|g|ml|l|ks|kus|1(?=\s+\d|\s+KC|\s+A:))\b\s*"
    rf"(?P<eq>=)?\s*(?P<rest>(?:(?:od|do|-|/|{_TAG}:|{NUM}|€)\s*)+(?:/?PP)?)", re.I)
_PER = re.compile(rf"(?P<num>{NUM})\s*€\s*/\s*(?:1\s*)?(?P<unit>kg|l|ks)\b", re.I)
_CARD_WORDS = re.compile(
    r"\bs kart(?:ou|ami)\b|\bs clubcard\b|lidl plus|kaufland card|\bbilla (?:card|bonus|kart)|bonus club|"
    r"(?:nakupn|vernostn|klubov|zakaznick)\w* kart|\bpre clenov\b|\bclensk\w+ cen|\bs aplikaciou\b")
_COUPON_WORDS = re.compile(r"\bkupon")


def _tag_before(text: str, start: int) -> str:
    before = fold(text[max(0, start - 22):start])
    if re.search(r"lp:\s*\(?$|(kartou|card|plus|clubcard):?\s*\(?$", before):
        return "card"
    if re.search(r"kupon\w*:?\s*\(?$", before):
        return "coupon"
    return ""


def stated_prices(text: str) -> tuple[list, str]:
    """All printed unit prices, and the text without them (so that '1 kg' there is not read as a size)."""
    found, spans = [], []
    for match in _HEAD.finditer(text):
        opened = "(" in match.group(0)[:match.start("amount") - match.start() + 1] or "=" in match.group(0)[
            :match.start("amount") - match.start()]
        if not match["eq"] and not opened:
            continue                                    # "1 kg 2,50" alone proves nothing
        after = text[match.end():match.end() + 4].lower()
        if re.match(r"\s*(kg|g|ml|l|ks)\b", after):
            continue                                    # "10 x 100 g = 1 kg"
        unit = match["unit"].lower()
        unit = "l" if unit == "1" else unit             # "=11 0,39" is a misread "=1 l 0,39"
        per, scale = _SCALE[unit]
        factor = 1 / (number(match["amount"]) * scale)
        rest = match["rest"]
        drained = rest.upper().rstrip().endswith("PP")
        outer = _tag_before(text, match.start("amount"))
        is_range = bool(re.search(r"\b(od|do)\b", rest, re.I) or re.search(r"\d\s*€?\s*[-/]\s*\d", rest))
        for part in re.finditer(rf"(?:(?P<tag>{_TAG}):\s*)?(?P<num>{NUM})", rest, re.I):
            tag = (part["tag"] or "").upper()
            tag = {"KC": "card", "LP": "card", "A": "normal", "BC": "normal"}.get(tag, outer)
            decimals = len(re.split("[.,]", part["num"])[1]) if re.search("[.,]", part["num"]) else 0
            if not decimals and number(part["num"]) > 100:
                continue
            found.append(Stated(number(part["num"]) * factor, per, .51 * 10 ** -max(decimals, 2) * factor,
                                tag, drained, is_range))
        spans.append(match.span())
    for match in _PER.finditer(text):
        if not any(a <= match.start() < b for a, b in spans):
            found.append(Stated(number(match["num"]), match["unit"].lower(), .0051,
                                _tag_before(text, match.start())))
            spans.append(match.span())
    for start, end in sorted(spans, reverse=True):
        text = text[:start] + " · " + text[end:]
    return [s for s in found if s.value > 0], text


# ---------------------------------------------------------------- quantities

@dataclass
class Quantity:
    amount: float           # in kg, l or ks
    per: str
    label: str              # text for the screen
    span: bool = False      # a range such as "35 - 50 g"


_NOISE = re.compile(
    r"(?:100 g )?vyroben\w* zo? \d+ ?g masa|\+ ?\d+ ?(?:g|ml) (?:zadarmo|navyse)|"
    r"(?:\+ ?)?zaloh\w* za (?:obal|flasu)[^·]*|(?:v akciovej |aj )?(?:v )?ponuke aj [^·]*|"
    r"hmotnost bez glazury|\d+(?:[.,]\d+)?(?:\s*-\s*\d+)? ?%|\d+(?:[.,]\d+)? ?€|cena za 1 (?:ks|bal\w*)[^·]*|"
    r"cena za \d kusy? [\d,.]+|cena plati[^·]*|(?:pri kupe|kupte)[^·]*|\+ ?\d+ ?ks\b|\d+(?:[.,]\d+)?\s*-\s*\d+ ?cm")
_DRAINED = re.compile(rf"(?:pevny podiel|p\. ?p\.|bez glazury)\s*(?:(\d+)\s*[x×]\s*)?({NUM})\s*(kg|g|ml|l)\b"
                      rf"(?:\s*/\s*{NUM}\s*(?:kg|g|ml|l)\b)?")
_PRICED = re.compile(r"cena za (\d+(?:,\d+)?) ?(kg|g|l|ml)\b")
_QTY = re.compile(
    rf"(?<![\d,.])(?:(?P<times>\d{{1,3}})\s*[x×]\s*)?(?P<a>{NUM})\s*(?P<ua>{_UNIT})?"
    rf"(?:\s*(?:-|/|do)\s*(?P<b>{NUM}))?\s*(?P<unit>{_UNIT})\b(?:\s*=\s*{NUM}\s*(?:kg|g|ml|l)\b)?")


def _plain(text: str) -> str:
    return fold(text).replace("×", "x")


def drained_weights(text: str) -> list:
    result = []
    for times, value, unit in _DRAINED.findall(_plain(text)):
        per, scale = _SCALE[unit]
        result.append(Quantity(int(times or 1) * number(value) * scale, per, ""))
    return result


def quantities(text: str) -> list:
    """Pack sizes in the text. `text` must already be without stated unit prices."""
    text = _plain(text)
    priced = _PRICED.search(text)
    if priced:
        per, scale = _SCALE[priced[2]]
        return [Quantity(number(priced[1]) * scale, per, f"{show(priced[1])} {priced[2]}")]
    text = _NOISE.sub(" · ", _DRAINED.sub(" · ", text))
    result = []
    for match in _QTY.finditer(text):
        unit = match["unit"]
        per, scale = _SCALE[unit]
        times = int(match["times"] or 1)
        word = _WORD_UNIT.get(unit, unit)
        first = number(match["a"])
        prefix = f"{times} × " if times > 1 else ""
        if match["b"]:
            first_scale = _SCALE[match["ua"]][1] if match["ua"] else scale
            low, high = first * first_scale, number(match["b"]) * scale
            if match["ua"] and _SCALE[match["ua"]][0] != per:       # "1 ks/65 g"
                result.append(Quantity(high * times, per, f"{prefix}{show(match['b'])} {word}"))
                continue
            low_text = show(match["a"]) + (f" {match['ua']}" if match["ua"] and match["ua"] != unit else "")
            if low > high:
                low, high = high, low
                label = f"{prefix}{show(match['b'])} – {show(match['a'])} {word}" if low_text == show(match["a"]) else None
            else:
                label = f"{prefix}{low_text} – {show(match['b'])} {word}"
            if low == high or label is None:
                result.append(Quantity(high * times, per, f"{prefix}{show(match['b'])} {word}"))
            else:
                result += [Quantity(low * times, per, label, True), Quantity(high * times, per, label, True)]
        else:
            result.append(Quantity(first * times * scale, per, f"{prefix}{show(match['a'])} {word}"))
    result = [q for q in result if q.amount > 0]
    by_weight = [q for q in result if q.per != "ks"]
    return by_weight or result


def pack(unit: str, description: str, name: str) -> list:
    """The pack size: from the unit field, else from the description, else from the name."""
    priced = _PRICED.search(_plain(description))
    if priced:
        return quantities(priced[0])
    unit_found = quantities(unit)
    if unit_found and unit_found[0].per != "ks":
        return unit_found
    rest = quantities(description)
    if rest and (rest[0].per != "ks" or not unit_found):
        return rest
    if unit_found or rest:
        return unit_found or rest
    found = quantities(name)
    if found:
        return found
    if re.search(r"\bzvazok\b", _plain(f"{unit} {description} {name}")):
        return [Quantity(1, "bunch", "1 zväzok")]           # no unit price: a bunch is not a measure
    if re.fullmatch(r"(1 )?(ks|kus)", _plain(unit)) or re.search(r"(?:^|· ?)kus\b", _plain(description)):
        return [Quantity(1, "ks", "1 ks")]
    return []


def size_label(sizes: list) -> str | None:
    """One label if the text gives one size; a list of 2 sizes is shown as both; more is too unclear."""
    labels = list(dict.fromkeys(q.label for q in sizes))
    if len(labels) == 1:
        return labels[0]
    if len(labels) == 2 and not any(q.span for q in sizes):
        return " alebo ".join(labels)
    return None


# ---------------------------------------------------------------- unit price and conditions

@dataclass
class Reading:
    size: str | None = None
    unit_price: float | None = None
    per: str | None = None
    unit_source: str | None = None
    card: bool = False
    coupon: bool = False
    min_pieces: int | None = None
    problem: str | None = None      # reason code when the condition cannot be decided
    notes: list = field(default_factory=list)


def cents(value: float) -> float:
    """Two decimals, half up as on a price tag (8,725 becomes 8,73)."""
    return math.floor(value * 100 + .5 + 1e-7) / 100


def _close(a: float, b: float, slack: float = 0) -> bool:
    return abs(a - b) <= max(slack, .012 * b, .0051)


def min_pieces(text: str) -> int | None:
    plain = fold(text)
    found = {int(n) for n in re.findall(r"(?:pri kupe|pri nakupe|kupte)\s*(?:od |aspon |min\.? ?)?(\d+)\s*(?:ks|kus|a viac|zaplatte)", plain)}
    found |= {int(a) + int(b) for a, b in re.findall(
        r"(?<![\d,.])(\d) ?\+ ?(\d)(?![\d,.]| ?(?:g|kg|ml|l|x|%|€)\b)", plain)}
    found = {n for n in found if 2 <= n <= 24}
    return min(found) if len(found) == 1 else (max(found) if found else None)


def read(name: str, description: str, unit: str, price: float, source_price: float | None,
         source_per: str | None) -> Reading:
    result = Reading()
    stated, rest = stated_prices(description)
    unit_stated, unit_rest = stated_prices(unit)
    stated += unit_stated
    sizes = pack(unit_rest, rest, name)
    drained = drained_weights(rest) + drained_weights(unit_rest)
    text = f"{name} · {description} · {unit}"
    result.min_pieces = min_pieces(text)
    result.size = size_label(sizes)

    def fits(s: Stated, amounts: list) -> bool:
        return any(q.per == s.per and _close(price / q.amount, s.value, s.slack) for q in amounts)

    # Which of the printed prices is the one that belongs to the shown price?
    everything = sizes + drained
    if source_price and source_per:
        everything = everything + [Quantity(price / source_price, source_per, "")]
    matching = [s for s in stated if fits(s, everything)]

    special = [s for s in stated if s.tag in ("card", "coupon")]
    if special:
        def gap(s):
            return min((abs(price / q.amount - s.value) / s.value for q in everything if q.per == s.per), default=9)
        best_special = min(special, key=gap)
        normal = [s for s in stated if s.tag not in ("card", "coupon")]
        best_normal = min(normal, key=gap, default=None)
        near_special = best_special in matching
        near_normal = best_normal is not None and best_normal in matching
        if near_special and near_normal and abs(gap(best_special) - gap(best_normal)) > .004:
            near_special = gap(best_special) < gap(best_normal)
            near_normal = not near_special
        # "1 kg · S kupónom: 1 kg = 0,99" at 1,19 €: the coupon price is a lower one, so this one needs no coupon.
        dearer = not normal and sizes and not near_special and all(
            q.per == s.per and 1.02 < price / q.amount / s.value < 2 for s in special for q in sizes)
        if dearer:
            pass
        elif near_special == near_normal:
            result.problem = "unclear-condition"
        elif near_special:
            result.card, result.coupon = best_special.tag == "card", best_special.tag == "coupon"
            matching = [s for s in matching if s.tag == best_special.tag]
        else:
            matching = [s for s in matching if s.tag not in ("card", "coupon")]
    else:
        plain = fold(text)
        for words, key in ((_CARD_WORDS, "card"), (_COUPON_WORDS, "coupon")):
            match = words.search(plain)
            if not match:
                continue
            # "s kartou 0,99 €": the condition belongs to the shown price only if the numbers agree
            near = re.match(rf"\w*\s*(?:cena|iba|len|za)?\s*:?\s*({NUM})\s*€", plain[match.end():])
            if near is None or abs(number(near[1]) - price) < .005:
                setattr(result, key, True)

    # "cca 1450 g, 2,65 €/kg" at 2,65 €: the shown price is the price of one kilo, not of the pack.
    whole = [s for s in stated if s.per in ("kg", "l") and not s.range and abs(s.value - price) < .005]
    if whole and not matching:
        result.size, result.unit_price, result.per = f"1 {whole[0].per}", cents(whole[0].value), whole[0].per
        result.unit_source = "source"
        return result

    # "/PP" marks a price for the drained weight; without that weight only its plausibility can be checked.
    if not drained and len({round(q.amount, 4) for q in sizes}) == 1:
        gross = price / sizes[0].amount
        matching += [s for s in stated if s.drained and s.per == sizes[0].per and s not in matching
                     and .3 <= gross / s.value <= 1.02]

    # Drained weight wins: that is how shops print it and the only fair way to compare tins.
    wet = [s for s in matching if s.drained or fits(s, drained)]
    dry = [s for s in matching if s not in wet]
    pick = wet or dry
    if len({s.value for s in pick}) == 1 and pick[0].range:
        pass                                                # "od 24,95": only the cheapest variety is known
    elif pick:
        values = [s.value for s in pick]
        if len({s.per for s in pick}) == 1 and max(values) <= min(values) * 1.06:
            printed = max(values)
            result.unit_price, result.per, result.unit_source = cents(printed), pick[0].per, "source"
    elif stated and not sizes and not special and len(stated) == 1 and not stated[0].range:
        implied = price / stated[0].value                   # no size given, but one clear printed price
        if .005 <= implied <= 10:
            result.unit_price, result.per, result.unit_source = cents(stated[0].value), stated[0].per, "source"
    elif stated and not special and result.min_pieces is None and sizes:
        result.notes.append("stated unit price does not fit")
    elif drained and len({round(q.amount, 4) for q in drained}) == 1:
        result.unit_price, result.per = cents(price / drained[0].amount), drained[0].per
        result.unit_source = "calculated"
    elif drained:
        pass
    else:
        amounts = {(round(q.amount, 5), q.per) for q in sizes}
        kinds = {q.per for q in sizes} - {"bunch"}
        calculated = None
        if len(kinds) == 1 and amounts:
            low, high = min(a for a, _ in amounts), max(a for a, _ in amounts)
            if high <= low * 1.06:                           # "470/485 g": use the dearer reading
                calculated = price / low
        if source_price and source_per in ("kg", "l", "ks"):
            same = source_per in kinds and calculated and _close(calculated, source_price)
            if same or not sizes:
                result.unit_price, result.per, result.unit_source = cents(source_price), source_per, "source"
        elif calculated:
            result.unit_price, result.per, result.unit_source = cents(calculated), kinds.pop(), "calculated"
    if result.unit_price is not None and result.unit_price <= 0:
        result.unit_price = result.per = result.unit_source = None
    if result.size is None and not sizes and result.unit_price and _close(result.unit_price, price):
        result.size = f"1 {result.per}"
    return result
