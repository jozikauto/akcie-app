"""Leaflet pages of kdejeakcia.sk: finds and downloads the page images the offers point to.

The same politeness as the price source: one request after another, at least MIN_INTERVAL seconds apart,
honest User-Agent, no redirects followed, and a full stop at 401, 403, 429 or a bot check. Every page is
kept in a cache folder, so it is never fetched twice. Everything downloaded is untrusted data.
"""
from __future__ import annotations

import hashlib
import html
import logging
import re
import time
import urllib.error
import urllib.request
from collections import Counter
from dataclasses import dataclass
from pathlib import Path

from .sources.kdejeakcia import MIN_INTERVAL, TIMEOUT, USER_AGENT, Blocked, _NoRedirect
from .util import atomic_write_bytes

log = logging.getLogger("collector")

MAX_HTML = 12_000_000
MAX_IMAGE = 6_000_000
MAX_FAILS_IN_A_ROW = 4
LINK = re.compile(r"(https://kdejeakcia\.sk/letaky/[A-Za-z0-9_-]{1,200})#strana-(\d{1,4})"
                  r"~(\d{1,3}(?:\.\d+)?),(\d{1,3}(?:\.\d+)?),(\d{1,3}(?:\.\d+)?),(\d{1,3}(?:\.\d+)?)")
IMAGE_URL = re.compile(r"https://storage\.googleapis\.com/letaky-19d85\.firebasestorage\.app/"
                       r"((?:[A-Za-z0-9_-][A-Za-z0-9._-]*/){1,4})page-(\d{1,4})\.(?:webp|jpg|jpeg|png)")
PAGE_ENTRY = re.compile(r'"pageNumber":(\d{1,4}),"imageUrl":"([^"]{1,600})"')
MAIN_IMAGE = re.compile(r'property="og:image" content="([^"]{1,600})"')
CHALLENGE = re.compile(r"cf-chl|challenge-platform|just a moment|captcha", re.I)


class OutOfTime(Exception):
    """The time limit for pictures is over. The next run continues."""


@dataclass(frozen=True)
class Spot:
    """Where an offer is: leaflet address, page number and the box in percent of the page."""
    leaflet: str
    page: int
    box: tuple


def read_link(url: object) -> Spot | None:
    match = LINK.fullmatch(url) if isinstance(url, str) else None
    if not match:
        return None
    x, y, w, h = (float(match[n]) for n in range(3, 7))
    # A little over 100 is only rounding. The box is cut at the page edge.
    if x >= 100 or y >= 100 or w > 101 or h > 101 or x + w > 102 or y + h > 102:
        return None
    w, h = min(w, 100 - x), min(h, 100 - y)
    if w < 3 or h < 3:
        return None
    return Spot(match[1], int(match[2]), (x, y, w, h))


def page_addresses(text: str) -> dict:
    """Page number -> image address, only for the leaflet this HTML is about.
    The HTML also shows covers of other leaflets, so the folder of the main image decides."""
    text = html.unescape(text).replace('\\"', '"').replace("\\/", "/")
    main = [m for m in map(IMAGE_URL.fullmatch, MAIN_IMAGE.findall(text)) if m]
    entries = [(int(n), m) for n, u in PAGE_ENTRY.findall(text) if (m := IMAGE_URL.fullmatch(u))]
    if main:
        folder = main[0][1]
    elif entries:
        (folder, most), *others = Counter(m[1] for _, m in entries).most_common(2)
        if others and most < 3 * others[0][1]:      # not clear which leaflet is the right one
            return {}
    else:
        return {}
    return {number: m[0] for number, m in entries if m[1] == folder}


def image_kind(body: bytes) -> str | None:
    if body[:4] == b"RIFF" and body[8:12] == b"WEBP":
        return "webp"
    if body[:3] == b"\xff\xd8\xff":
        return "jpg"
    if body[:8] == b"\x89PNG\r\n\x1a\n":
        return "png"
    return None


def _http_get(url: str, limit: int, seconds: float) -> bytes:
    end = time.monotonic() + seconds
    request = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    with urllib.request.build_opener(_NoRedirect).open(request, timeout=min(TIMEOUT, max(1, seconds))) as response:
        body = b""
        while part := response.read(65536):
            body += part
            if len(body) > limit:
                raise ValueError("answer too large")
            if time.monotonic() > end:
                raise TimeoutError("answer too slow")
        return body


class Pages:
    """Page images from the cache or the network. `stopped` says why nothing more is downloaded."""

    def __init__(self, cache: Path, seconds: float, offline: bool = False, http_get=_http_get, sleep=time.sleep, clock=time.monotonic):
        self.cache = Path(cache)
        self.offline = offline
        self.stopped = "no network wanted" if offline else None
        self.downloads = 0
        self._get, self._sleep, self._clock = http_get, sleep, clock
        self._end = clock() + seconds
        self._last = None
        self._fails = 0
        self._addresses = {}
        self._used = set()

    def left(self) -> float:
        return self._end - self._clock()

    def _download(self, url: str, limit: int, check) -> bytes:
        """check(body) raises when the answer is not what we expect."""
        if self.stopped:
            raise Blocked(self.stopped)
        pause = 0 if self._last is None else max(0, MIN_INTERVAL - (self._clock() - self._last))
        if self.left() < pause + 2:
            self.stopped = "time limit"
            raise OutOfTime(self.stopped)
        if pause:
            self._sleep(pause)
        self._last = self._clock()
        self.downloads += 1
        try:
            body = self._get(url, limit, min(60, self.left()))
            check(body)
        except Exception as error:
            self._fails += 1
            if isinstance(error, Blocked):
                self.stopped = str(error)
            elif isinstance(error, urllib.error.HTTPError) and (error.code in (401, 403, 429) or error.code < 400):
                self.stopped = f"HTTP {error.code}"
            elif self._fails >= MAX_FAILS_IN_A_ROW:
                self.stopped = f"{self._fails} failures in a row"
            raise
        self._fails = 0
        return body

    def _file(self, url: str) -> Path:
        path = self.cache / hashlib.sha256(url.encode()).hexdigest()[:32]
        self._used.add(path.name)
        return path

    def _load(self, url: str, limit: int, check) -> bytes:
        path = self._file(url)
        try:
            return path.read_bytes()
        except OSError:
            pass
        body = self._download(url, limit, check)
        atomic_write_bytes(path, body)
        return body

    @staticmethod
    def _check_html(body: bytes) -> None:
        text = body.decode("utf-8", "replace")
        if not page_addresses(text):
            if CHALLENGE.search(text):
                raise Blocked("bot check")
            raise ValueError("no page images in the leaflet")

    @staticmethod
    def _check_image(body: bytes) -> None:
        if not image_kind(body):
            raise ValueError("not a picture")

    def image(self, leaflet: str, page: int) -> bytes:
        if leaflet not in self._addresses:
            self._addresses[leaflet] = {}               # asked once per run, also when it fails
            body = self._load(leaflet, MAX_HTML, self._check_html)
            self._addresses[leaflet] = page_addresses(body.decode("utf-8", "replace"))
        address = self._addresses[leaflet].get(page)
        if not address:
            raise ValueError("page is not in the leaflet")
        return self._load(address, MAX_IMAGE, self._check_image)

    def forget_old(self, days: int = 45) -> None:
        """Keeps the cache small."""
        limit = time.time() - days * 86400
        for path in self.cache.glob("*"):
            if re.fullmatch(r"[0-9a-f]{32}", path.name) and path.name not in self._used and path.stat().st_mtime < limit:
                path.unlink(missing_ok=True)
