"""The small interface every data source implements.

A source only fetches and unpacks. It does not judge offers: filtering, unit prices, history and
the failure guard live elsewhere, so that a second source (for example shop newsletters) can be
added without touching them.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Protocol


@dataclass
class RawOffer:
    """One offer as the source gave it. Every text is untrusted data. Anything may be None."""
    slug: str                       # the food page it was found under
    shop: object = None
    name: object = None
    brand: object = None
    description: object = None
    unit: object = None
    price: object = None
    original_price: object = None
    discount_pct: object = None
    unit_price: object = None       # value stated by the source
    unit_price_per: object = None
    valid_from: object = None
    valid_to: object = None
    leaflet_url: object = None


@dataclass
class FetchResult:
    offers: list = field(default_factory=list)      # list[RawOffer]
    ok: list = field(default_factory=list)          # slugs answered
    missing: list = field(default_factory=list)     # slugs the source does not know (404)
    failed: dict = field(default_factory=dict)      # slug -> reason
    stopped: str | None = None                      # reason why the run was cut short


class Source(Protocol):
    name: str
    url: str

    def fetch(self, slugs: list) -> FetchResult: ...
