"""Adds a picture to every offer: the offer cut out of the leaflet page (`full`) and the product alone (`thumb`).

Pictures are an extra. Whatever goes wrong here ends as `picture: null` and a line in the log; the prices are
always saved. Pictures that already exist are used again, also when Pillow is missing.
"""
from __future__ import annotations

import hashlib
import io
import logging
import re
from collections import Counter, defaultdict
from pathlib import Path

from .config import ALL_SHOPS
from .pages import Pages, read_link
from .util import atomic_write_bytes

try:
    from PIL import Image, features
    from . import cutout
    READY = features.check("webp")
except Exception:           # not installed or damaged: old pictures still work
    READY = False

log = logging.getLogger("collector")

SECONDS = 900               # time limit for all pictures of one run
FULL_SIDE = 720
FULL_BYTES, THUMB_BYTES = 60_000, 14_000
MAX_PIXELS = 12_000_000
VERSION = 1                 # a new number makes every picture again (all pages are downloaded again)
PREFIX = "data/pictures/"
OWN_FILE = re.compile(r"[a-z0-9]{1,40}-[0-9a-f]{10}(?:-t)?\.webp")


def base_name(offer_id: str, spot) -> str:
    """Safe file name. It changes when the offer moves to another place, page or leaflet."""
    safe = offer_id if re.fullmatch(r"[a-z0-9]{1,40}", offer_id) else hashlib.sha256(offer_id.encode()).hexdigest()[:20]
    place = f"{VERSION}|{spot.leaflet}|{spot.page}|{spot.box}"
    return f"{safe}-{hashlib.sha256(place.encode()).hexdigest()[:10]}"


def webp_size(path: Path) -> tuple | None:
    """Width and height of a simple WebP file, as written by save(). Works without Pillow."""
    try:
        with open(path, "rb") as file:
            head = file.read(30)
        whole = path.stat().st_size
    except OSError:
        return None
    if len(head) < 30 or head[:4] != b"RIFF" or head[8:16] != b"WEBPVP8 " or head[23:26] != b"\x9d\x01\x2a" \
            or int.from_bytes(head[4:8], "little") + 8 != whole:
        return None
    return int.from_bytes(head[26:28], "little") & 0x3FFF, int.from_bytes(head[28:30], "little") & 0x3FFF


def existing(folder: Path, name: str) -> dict | None:
    size = webp_size(folder / f"{name}.webp")
    if not size or not 0 < min(size) <= max(size) <= FULL_SIDE or webp_size(folder / f"{name}-t.webp") != (240, 240):
        return None
    return {"full": f"{PREFIX}{name}.webp", "thumb": f"{PREFIX}{name}-t.webp", "w": size[0], "h": size[1]}


def open_page(body: bytes):
    """Decodes an untrusted picture. Only three formats, and the size is checked before the pixels are read."""
    image = Image.open(io.BytesIO(body), formats=("WEBP", "JPEG", "PNG"))
    if min(image.size) < 200 or image.width * image.height > MAX_PIXELS:
        raise ValueError(f"strange page size {image.size}")
    return image.convert("RGB")


def _webp(image, limit: int) -> bytes:
    while True:
        for quality in (82, 74, 65, 55, 45):
            out = io.BytesIO()
            image.save(out, "WEBP", quality=quality, method=4)
            if out.tell() <= limit:
                return out.getvalue()
        if max(image.size) <= 240:
            return out.getvalue()
        image = image.resize((max(1, image.width * 4 // 5), max(1, image.height * 4 // 5)))


def _pixels(image, box: tuple) -> tuple:
    x, y, w, h = box
    return (round(x * image.width / 100), round(y * image.height / 100),
            round((x + w) * image.width / 100), round((y + h) * image.height / 100))


def make(page, spot, others: list, common: set) -> tuple:
    """(full, thumb) as WebP bytes."""
    box = _pixels(page, spot.box)
    product = cutout.find_product(page, box, common, [_pixels(page, o) for o in others])
    thumb = _webp(cutout.thumbnail(page, box, product), THUMB_BYTES)
    if product:             # the source sometimes cuts the product: then the full picture is a little larger
        box = (min(box[0], round(product[0])), min(box[1], round(product[1])),
               max(box[2], round(product[2])), max(box[3], round(product[3])))
    full = page.crop(box)
    full.thumbnail((FULL_SIDE, FULL_SIDE), Image.Resampling.LANCZOS)
    return _webp(full, FULL_BYTES), thumb


def fill(data: dict, folder: Path, pages: Pages | None) -> None:
    """Sets `picture` of every offer. Without `pages` only existing files are used. Never raises."""
    offers = data["offers"]
    for offer in offers:
        offer["picture"] = None
    try:
        _fill(offers, Path(folder), pages)
    except Exception:
        log.exception("pictures stopped, the offers are saved without the missing ones")
    have = Counter(o["shop"] for o in offers if o["picture"])
    log.info("pictures: %d of %d offers %s, %d downloads", have.total(), len(offers),
             {s: have[s] for s in ALL_SHOPS}, pages.downloads if pages else 0)


def _fill(offers: list, folder: Path, pages: Pages | None) -> None:
    missing, boxes = defaultdict(list), defaultdict(set)
    for offer in offers:
        spot = read_link(offer["leafletUrl"])
        if not spot:
            if offer["leafletUrl"]:
                log.debug("no picture position: %s", offer["leafletUrl"])
            continue
        name = base_name(offer["id"], spot)
        boxes[spot.leaflet, spot.page].add(spot.box)
        offer["picture"] = existing(folder, name)
        if not offer["picture"]:
            missing[spot.leaflet, spot.page].append((offer, spot, name))
    if not missing or not pages:
        return
    if not READY:
        log.warning("Pillow is not installed, no new pictures. Run: python -m pip install -r collector/requirements.txt")
        return
    for (leaflet, number), wanted in sorted(missing.items(), key=lambda item: item[0]):
        if pages.left() <= 0:
            pages.stopped = pages.stopped or "time limit"
            break
        try:
            page = open_page(pages.image(leaflet, number))
            common = cutout.common_colours(page, wanted[0][0]["shop"])
        except Exception as error:
            # After a stop, pages that are already in the cache still work, so the loop goes on.
            log.debug("no page %s of %s: %s: %s", number, leaflet, type(error).__name__, error)
            continue
        for offer, spot, name in wanted:
            try:
                full, thumb = make(page, spot, sorted(boxes[leaflet, number] - {spot.box}), common)
                atomic_write_bytes(folder / f"{name}.webp", full)
                atomic_write_bytes(folder / f"{name}-t.webp", thumb)
                offer["picture"] = existing(folder, name)
            except Exception as error:
                log.warning("no picture for %s: %s: %s", offer["id"], type(error).__name__, error)
    if pages.stopped and not pages.offline:
        log.warning("picture download stopped: %s. The next run continues.", pages.stopped)
    pages.forget_old()


def clean(data: dict, folder: Path) -> None:
    """Deletes picture files that no offer uses. Files with other names are left alone. Never raises."""
    used = {Path(o["picture"][k]).name for o in data["offers"] if o.get("picture") for k in ("full", "thumb")}
    gone = 0
    try:
        for path in Path(folder).glob("*.webp"):
            if path.name not in used and OWN_FILE.fullmatch(path.name):
                path.unlink(missing_ok=True)
                gone += 1
    except OSError as error:
        log.warning("old pictures stay: %s", error)
    if gone:
        log.info("deleted %d old picture files", gone)
