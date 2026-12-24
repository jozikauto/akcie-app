"""Shops, groups, foods and limits. Foods and their filter words live in foods.toml."""
from __future__ import annotations

import re
import tomllib
from dataclasses import dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "collector" / "data"
APP_JSON = ROOT / "app" / "data" / "offers.json"

SHOPS = {"lidl": "Lidl", "kaufland": "Kaufland", "billa": "Billa", "coop": "COOP Jednota", "fresh": "Fresh"}
# Shown too, but not watched by the guard: smaller, or partly from the second source.
ALL_SHOPS = {**SHOPS, "tesco": "Tesco", "milk-agro": "Milk-Agro"}
GROUPS = {
    "ovocie-zelenina": "Ovocie a zelenina", "maso-udeniny": "Mäso a údeniny",
    "mliecne-vajcia": "Mliečne výrobky a vajcia", "pecivo": "Pečivo",
    "trvanlive": "Trvanlivé potraviny", "napoje": "Nápoje", "ostatne": "Ostatné"}

# Shops whose leaflet prints a loyalty card price beside the normal one. When the source gives one leaflet
# picture two prices without any words, the lower one is the card price there (checked on 2026-12-24:
# every Kaufland pair that did have words was "KC", Kaufland Card, for the lower price).
CARD_TWIN_SHOPS = {"kaufland"}

MAX_DAYS = 100              # longest believable offer; Billa's seasonal catalogue runs about 70 days
KEEP_DAYS = 400             # older offers leave the database


@dataclass(frozen=True)
class Food:
    id: str
    name: str
    group: str
    match: re.Pattern
    need: re.Pattern | None
    never: re.Pattern | None
    low: float
    high: float
    word: re.Pattern | None = None      # the product word a good name should have


@dataclass(frozen=True)
class Foods:
    items: tuple
    nonfood: re.Pattern
    gift: re.Pattern

    def __iter__(self):
        return iter(self.items)

    def get(self, food_id: str) -> Food:
        return next(f for f in self.items if f.id == food_id)


def _pattern(text: str | None, shared: dict) -> re.Pattern | None:
    if not text:
        return None
    for key, value in shared.items():
        text = text.replace("@" + key, value)
    return re.compile(rf"\b(?:{text})")


def load_foods(path: Path | None = None) -> Foods:
    data = tomllib.loads((path or Path(__file__).with_name("foods.toml")).read_text("utf-8"))
    shared = data["shared"]
    lists = {k: shared[k] for k in ("plod", "maso")}
    items = tuple(Food(f["id"], f["name"], f["group"], _pattern(f["match"], lists), _pattern(f.get("need"), lists),
                       _pattern(f.get("not"), lists), f["min"], f["max"], _pattern(f.get("word"), lists)) for f in data["food"])
    return Foods(items, _pattern(shared["nonfood"], {}), _pattern(shared["gift"], {}))
