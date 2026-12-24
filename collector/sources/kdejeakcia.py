"""kdejeakcia.sk, only the public path /api/products/{slug}.

Polite by design: one request after another, at least MIN_INTERVAL seconds between starts, honest
User-Agent, no redirects followed, and the run stops at once on 403, 429 or a page that is not JSON
(a possible bot check). It is meant to run three times a day. Nothing here tries to get around a block.
"""
from __future__ import annotations

import json
import logging
import re
import time
import urllib.error
import urllib.request
from pathlib import Path

from ..util import atomic_write_bytes, atomic_write_text
from .base import FetchResult, RawOffer

log = logging.getLogger("collector")

BASE = "https://kdejeakcia.sk/api/products/"
USER_AGENT = "AkcieApp/1.0 (non-commercial grocery offers app; max 1 request per second, three times a day)"
MIN_INTERVAL = 1.25
TIMEOUT = 20
WHOLE_ANSWER = 60           # seconds; a server that sends one byte now and then must not hold up the run
MAX_BYTES = 5_000_000
MAX_FAILS_IN_A_ROW = 4
SLUG = re.compile(r"[a-z0-9-]+")


class Blocked(Exception):
    """The site does not want this request. Stop, never retry."""


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None


def read_answer(response, limit: int, seconds: float) -> bytes:
    """The whole body, but not more than `limit` bytes and not longer than about `seconds`."""
    end = time.monotonic() + seconds
    body = bytearray()
    while part := response.read1(65536):
        body += part
        if len(body) > limit:
            raise ValueError("answer too large")
        if time.monotonic() > end:
            raise TimeoutError("answer too slow")
    return bytes(body)


def _http_get(url: str) -> bytes:
    request = urllib.request.Request(url, headers={"User-Agent": USER_AGENT, "Accept": "application/json"})
    with urllib.request.build_opener(_NoRedirect).open(request, timeout=TIMEOUT) as response:
        body = read_answer(response, MAX_BYTES, WHOLE_ANSWER)
        if "json" not in response.headers.get("Content-Type", ""):
            raise Blocked("answer is not JSON")
        return body


def parse(slug: str, body: bytes) -> list:
    data = json.loads(body.decode("utf-8"))
    if not isinstance(data, dict) or data.get("success") is not True or not isinstance(data.get("offers"), list):
        raise ValueError("unexpected answer")
    if data.get("currency") not in (None, "EUR"):
        raise ValueError("unexpected currency")
    result = []
    for item in data["offers"]:
        if not isinstance(item, dict):
            continue
        unit_price = item.get("unitPrice")
        unit_price = unit_price if isinstance(unit_price, dict) else {}
        result.append(RawOffer(
            slug=slug, shop=item.get("shop"), name=item.get("name"), brand=item.get("brand"),
            description=item.get("description"), unit=item.get("unit"), price=item.get("price"),
            original_price=item.get("originalPrice"), discount_pct=item.get("discountPct"),
            unit_price=unit_price.get("price"), unit_price_per=unit_price.get("per"),
            valid_from=item.get("validFrom"), valid_to=item.get("validTo"),
            leaflet_url=item.get("leafletUrl")))
    return result


class KdeJeAkcia:
    name = "kdejeakcia.sk"
    url = "https://kdejeakcia.sk"

    def __init__(self, raw_dir: Path, resume: bool = False, http_get=_http_get,
                 sleep=time.sleep, clock=time.monotonic):
        self.raw_dir = Path(raw_dir)
        self.resume = resume
        self._get, self._sleep, self._clock = http_get, sleep, clock
        self._last = None

    def _wait(self) -> None:
        if self._last is not None:
            pause = MIN_INTERVAL - (self._clock() - self._last)
            if pause > 0:
                self._sleep(pause)
        self._last = self._clock()

    def _request(self, slug: str) -> bytes:
        self._wait()
        return self._get(BASE + slug)

    def _load(self, slug: str) -> bytes:
        """One retry, only for server errors and network trouble."""
        try:
            return self._request(slug)
        except urllib.error.HTTPError as error:
            if error.code < 500:
                raise
        except (urllib.error.URLError, TimeoutError, ConnectionError):
            pass
        self._sleep(5)
        return self._request(slug)

    def fetch(self, slugs: list) -> FetchResult:
        result = FetchResult()
        in_a_row = 0
        for slug in slugs:
            if not SLUG.fullmatch(slug):
                raise ValueError(f"bad slug {slug!r}")
            path = self.raw_dir / f"{slug}.json"
            try:
                if self.resume and path.exists():
                    body = path.read_bytes()
                else:
                    body = self._load(slug)
                    atomic_write_bytes(path, body)
                result.offers += parse(slug, body)
                result.ok.append(slug)
                in_a_row = 0
                continue
            except Blocked as error:
                result.stopped = f"{slug}: {error}"
            except urllib.error.HTTPError as error:
                if error.code == 404:
                    log.info("slug %s: 404", slug)
                    result.missing.append(slug)
                    in_a_row = 0
                    continue
                result.failed[slug] = f"HTTP {error.code}"
                if error.code in (401, 403, 429) or error.code < 400:
                    result.stopped = f"{slug}: HTTP {error.code}"
            except Exception as error:  # network, JSON or format trouble with this one slug
                result.failed[slug] = f"{type(error).__name__}: {error}"
            in_a_row += 1
            if not result.stopped and in_a_row >= MAX_FAILS_IN_A_ROW:
                result.stopped = f"{in_a_row} failures in a row"
            if result.stopped:
                log.error("fetch stopped: %s", result.stopped)
                break
            log.warning("slug %s failed: %s", slug, result.failed.get(slug))
        atomic_write_text(self.raw_dir / "_fetch.json", json.dumps(
            {"missing": result.missing, "failed": result.failed, "stopped": result.stopped}, indent=1))
        return result


class RawFolder:
    """Offline replay of a folder saved by KdeJeAkcia. Never uses the network."""
    name = KdeJeAkcia.name
    url = KdeJeAkcia.url

    def __init__(self, raw_dir: Path):
        self.raw_dir = Path(raw_dir)

    def fetch(self, slugs: list) -> FetchResult:
        info_path = self.raw_dir / "_fetch.json"
        info = json.loads(info_path.read_text("utf-8")) if info_path.exists() else {}
        result = FetchResult(stopped=info.get("stopped"))
        for slug in slugs:
            path = self.raw_dir / f"{slug}.json"
            if not path.exists():
                if slug in info.get("missing", []):
                    result.missing.append(slug)
                else:
                    result.failed[slug] = info.get("failed", {}).get(slug, "not in raw folder")
                continue
            try:
                result.offers += parse(slug, path.read_bytes())
                result.ok.append(slug)
            except ValueError as error:
                result.failed[slug] = str(error)
        return result
