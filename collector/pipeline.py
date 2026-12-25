"""One run: fetch, check, guard, store, export, pictures, dump."""
from __future__ import annotations

import json
import logging
from collections import Counter
from datetime import datetime
from pathlib import Path

from . import ai, config, export, guard, look, pictures, rules, shown, store
from .sources import cenyslovensko
from .util import atomic_write_text, bratislava_date, iso_utc

log = logging.getLogger("collector")
OK, FAILED, REFUSED = 0, 1, 2


class Paths:
    def __init__(self, data: Path = config.DATA, app_json: Path = config.APP_JSON, env: Path = config.ROOT / ".env"):
        self.db, self.dump = Path(data) / "offers.db", Path(data) / "history.sql"
        self.rejected, self.app_json, self.env = Path(data) / "rejected.json", Path(app_json), Path(env)
        self.pictures, self.pages = self.app_json.parent / "pictures", Path(data) / "raw" / "pages"


def _report(slugs: list, raws: list, good: list, bad: list) -> None:
    log.info("offers kept: %d %s", len(good), dict(Counter(o.shop for o in good)))
    log.info("offers hidden: %d %s", len(bad), dict(Counter(r.reason for r in bad)))
    kept = Counter((f, o.shop) for o in good for f in o.foods)
    hidden = Counter((f, r.shop) for r in bad for f in r.foods)
    for slug in slugs:
        cells = " ".join(f"{s}:{kept[slug, s]}/{hidden[slug, s]}" for s in config.ALL_SHOPS)
        log.debug("kept/hidden %-22s %s", slug, cells)
    for r in bad:
        log.debug("hidden %s | %s | %s | %s", r.reason, r.shop, r.name, r.price)


def _earlier_second(paths: Paths, day: str, foods) -> list:
    """Offers of the second source in the last good file that are still valid."""
    groups = {f.id: f.group for f in foods}
    try:
        data = json.loads(paths.app_json.read_text("utf-8"))
        return [] if data.get("sample") is not False or export.validate(data) else [
            o for o in data["offers"] if o["source"] == cenyslovensko.NAME and o["validTo"] >= day
            and all(f in groups for f in o["foods"]) and groups[o["foods"][0]] == o["group"]]     # foods.toml may have changed
    except (OSError, ValueError, KeyError, TypeError, AttributeError):
        return []


def _earlier_about(paths: Paths) -> dict:
    """offer id -> what the source said about its kind, from the last good file."""
    try:
        return {o["id"]: o["about"] for o in json.loads(paths.app_json.read_text("utf-8"))["offers"] if o.get("about")}
    except (OSError, ValueError, KeyError, TypeError, AttributeError):
        return {}


def _second_offers(second, earlier: list, today, foods) -> list:
    """The second source is a bonus: whatever happens to it, the main prices are updated as usual."""
    if second is None:
        return earlier
    try:
        offers = cenyslovensko.offers(second(), today, {f.id: f.group for f in foods})
        offers = list({o["id"]: o for o in offers}.values())
    except Exception as error:
        log.warning("%s did not answer well, its last good offers are kept: %r", cenyslovensko.NAME, error)
        return earlier
    log.info("%s: %d offers %s", cenyslovensko.NAME, len(offers), dict(Counter(o["shop"] for o in offers)))
    return offers or earlier


def _build(db, today, stamp: str, foods, second, paths: Paths, good: list = ()) -> dict:
    """The data for the app. When offers of the second source break the format, the main offers go out without them."""
    earlier = _earlier_second(paths, today.isoformat(), foods)
    fresh = _second_offers(second, earlier, today, foods)
    about = _earlier_about(paths) | {o.id: o.about for o in good}
    for extra in [fresh] if fresh is earlier else [fresh, earlier]:
        if extra:
            try:
                return export.build(db, today, stamp, foods, extra, about)
            except Exception as error:
                log.warning("%s: offers left out: %r", cenyslovensko.NAME, error)
    return export.build(db, today, stamp, foods, about=about)


def run(source, moment: datetime, paths: Paths, foods=None, keys: dict | None = None, post=ai._post, pages=None, second=None) -> int:
    """`second` returns the records of the second source. `pages` may download leaflet pages for pictures. Without it only existing pictures are used."""
    foods = foods or config.load_foods()
    today, stamp = bratislava_date(moment), iso_utc(moment)
    day = today.isoformat()
    slugs = [f.id for f in foods]
    db = store.open_db(paths.db, paths.dump)
    try:
        fetched = source.fetch(slugs)
        for slug, reason in fetched.failed.items():
            log.warning("page %s failed: %s", slug, reason)
        if fetched.missing:
            log.warning("pages unknown to the source: %s", ", ".join(fetched.missing))
        helper = None
        keys = ai.read_keys(paths.env) if keys is None else keys
        if keys:
            helper = ai.Helper(db, keys, day, foods, post)
        good, bad = rules.process(fetched.offers, today, foods, helper)
        problem = guard.fetch_problem(len(slugs), len(fetched.missing), len(fetched.failed), fetched.stopped)
        if helper and not problem and helper.ask():
            good, bad = rules.process(fetched.offers, today, foods, helper)
        _report(slugs, fetched.offers, good, bad)

        counts = Counter(o.shop for o in good if o.shop in config.SHOPS)      # what the guard watches
        status = guard.FETCH
        if not problem:
            status = guard.LOW
            valid = Counter(o["shop"] for o in store.rows(db, "current = 1 AND valid_to >= ?", (day,)) if o["shop"] in config.SHOPS)
            problem, notes = guard.low_problem(counts, store.runs(db, day), valid, today)
            for note in notes:
                log.warning("%s", note)
        if problem:
            log.error("UPDATE REFUSED, last good data kept: %s", problem)
            store.save_run(db, day, stamp, status, problem[:300], counts)
            db.commit()
            store.write_dump(db, paths.dump)        # the refused day must be remembered for the 3 day rule
            return REFUSED

        store.save_offers(db, good, today)
        store.save_run(db, day, stamp, "ok", None, counts)
        data = _build(db, today, stamp, foods, second, paths, good)    # checked before anything is written
        pictures.fill(data, paths.pictures, pages)
        everything = {"offers": [dict(o) for o in data["offers"]]}  # files of hidden pictures and ended one-day offers stay, else they are made again
        look.apply(data, paths.app_json.parent.parent, db, keys.get("GEMINI_API_KEY"), day, post)
        shown.apply(data, paths.app_json.parent.parent, db, keys.get("GEMINI_API_KEY"), day, post)
        db.commit()
        atomic_write_text(paths.rejected, export.to_text(export.rejected(bad, stamp)))
        atomic_write_text(paths.app_json, export.to_text(data))
        store.write_dump(db, paths.dump)
        pictures.clean(everything, paths.pictures)
        log.info("saved %d offers for the app", len(data["offers"]))
        return OK
    finally:
        db.close()


def export_only(moment: datetime, paths: Paths, foods=None) -> int:
    foods = foods or config.load_foods()
    db = store.open_db(paths.db, paths.dump)
    try:
        last = store.last_success(db)
        if not last:
            log.error("nothing to export: the database has no successful run")
            return REFUSED
        today = bratislava_date(moment)
        data = _build(db, today, last, foods, None, paths)
        pictures.fill(data, paths.pictures, None)
        look.apply(data, paths.app_json.parent.parent, db, None, today.isoformat())     # stored answers only
        shown.apply(data, paths.app_json.parent.parent, db, None, today.isoformat())
        atomic_write_text(paths.app_json, export.to_text(data))
        log.info("exported %d offers", len(data["offers"]))
        return OK
    finally:
        db.close()


def pictures_only(paths: Paths, pages, day: str) -> int:
    """Fills missing pictures of the existing offers.json. Prices and lastUpdate stay as they are."""
    try:
        data = json.loads(paths.app_json.read_text("utf-8"))
    except FileNotFoundError:
        log.error("there is no offers.json yet")
        return REFUSED
    if data.get("sample") is not False or export.validate(data):
        log.error("offers.json is a sample or has a wrong format, nothing was changed")
        return REFUSED
    db = store.open_db(paths.db, paths.dump)
    try:
        pictures.fill(data, paths.pictures, pages)
        everything = {"offers": [dict(o) for o in data["offers"]]}  # files of hidden pictures and ended one-day offers stay, else they are made again
        key = ai.read_keys(paths.env).get("GEMINI_API_KEY")
        look.apply(data, paths.app_json.parent.parent, db, key, day)
        shown.apply(data, paths.app_json.parent.parent, db, key, day)
        db.commit()
        atomic_write_text(paths.app_json, export.to_text(data))
        store.write_dump(db, paths.dump)
    finally:
        db.close()
    pictures.clean(everything, paths.pictures)
    return OK
