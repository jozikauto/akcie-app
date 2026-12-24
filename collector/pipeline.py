"""One run: fetch, check, guard, store, export, dump."""
from __future__ import annotations

import logging
from collections import Counter
from datetime import datetime
from pathlib import Path

from . import ai, config, export, guard, rules, store
from .util import atomic_write_text, bratislava_date, iso_utc

log = logging.getLogger("collector")
OK, FAILED, REFUSED = 0, 1, 2


class Paths:
    def __init__(self, data: Path = config.DATA, app_json: Path = config.APP_JSON, env: Path = config.ROOT / ".env"):
        self.db, self.dump = Path(data) / "offers.db", Path(data) / "history.sql"
        self.rejected, self.app_json, self.env = Path(data) / "rejected.json", Path(app_json), Path(env)


def _report(slugs: list, raws: list, good: list, bad: list) -> None:
    log.info("offers kept: %d %s", len(good), dict(Counter(o.shop for o in good)))
    log.info("offers hidden: %d %s", len(bad), dict(Counter(r.reason for r in bad)))
    kept = Counter((f, o.shop) for o in good for f in o.foods)
    hidden = Counter((f, r.shop) for r in bad for f in r.foods)
    for slug in slugs:
        cells = " ".join(f"{s}:{kept[slug, s]}/{hidden[slug, s]}" for s in config.SHOPS)
        log.debug("kept/hidden %-22s %s", slug, cells)
    for r in bad:
        log.debug("hidden %s | %s | %s | %s", r.reason, r.shop, r.name, r.price)


def run(source, moment: datetime, paths: Paths, foods=None, keys: dict | None = None, post=ai._post) -> int:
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

        counts = Counter(o.shop for o in good)
        status = guard.FETCH
        if not problem:
            status = guard.LOW
            valid = Counter(o["shop"] for o in store.rows(db, "current = 1 AND valid_to >= ?", (day,)))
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
        data = export.build(db, today, stamp, foods)    # checked before anything is written
        db.commit()
        atomic_write_text(paths.rejected, export.to_text(export.rejected(bad, stamp)))
        atomic_write_text(paths.app_json, export.to_text(data))
        store.write_dump(db, paths.dump)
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
        data = export.build(db, bratislava_date(moment), last, foods)
        atomic_write_text(paths.app_json, export.to_text(data))
        log.info("exported %d offers", len(data["offers"]))
        return OK
    finally:
        db.close()
