"""Decides whether a run is good enough to replace the last good data.

Rules, in this order:
1. The fetch itself must be sound: not stopped by the site, and at most 10 % of the pages failed and at most
   20 % unknown (404). A run that breaks this rule is refused every time.
2. Without any earlier good run: at least FIRST_TOTAL offers and FIRST_SHOP from every shop.
3. Otherwise "usual" is the median of the last 7 good days. Refused as "low" when
   - the total is below half of usual, or one shop is below half of its usual,
   - AND accepting it would throw away stored offers that are still valid. If the stored offers have simply run
     out (leaflets ended on a holiday), old data has nothing left to protect: the update is accepted and the
     gap is logged. The app hides ended offers by itself, so nobody is shown less than before.
4. The app must not freeze for ever: what is low now is accepted as the new level when it was just as low on
   both calendar days before (refused as low, or already accepted), so on the third day. The totals of the
   three days must be alike (within a third). A failed fetch says nothing about the level and does not count.
5. Fewer than FLOOR offers are never accepted.

The collector runs three times a day, but all of this counts calendar days in Bratislava: the runs table has one
row a day, so neither the median nor the third day can be reached by several runs of one day. A good run earlier
today is part of "usual". The table travels in history.sql, which is written after a refused run too.
"""
from __future__ import annotations

from datetime import date, timedelta
from statistics import median

from .config import SHOPS

FIRST_TOTAL, FIRST_SHOP, FLOOR = 100, 5, 20
WINDOW = 7
LOW, FETCH = "refused-low", "refused-fetch"


def fetch_problem(asked: int, missing: int, failed: int, stopped: str | None) -> str | None:
    if stopped:
        return f"fetch stopped: {stopped}"
    if not asked or failed > asked * .1:
        return f"{failed} of {asked} pages failed"
    if missing > asked * .2:
        return f"{missing} of {asked} pages unknown to the source"
    return None


def low_problem(counts: dict, earlier: list, still_valid: dict, today: date) -> tuple[str | None, list]:
    """(reason to refuse or None, notes for the log)."""
    total = sum(counts.get(s, 0) for s in SHOPS)
    good = [r for r in earlier if r["status"] == "ok"][:WINDOW]
    notes = []
    if not good:
        weak = [s for s in SHOPS if counts.get(s, 0) < FIRST_SHOP]
        if total < FIRST_TOTAL or weak:
            return f"first run too small: {total} offers, weak shops: {', '.join(weak) or 'none'}", notes
        return None, notes
    level = {name: median(r[name] for r in good) for name in ("total", *SHOPS)}
    reasons, low = [], []
    for name, usual in level.items():
        have = total if name == "total" else counts.get(name, 0)
        stored = sum(still_valid.values()) if name == "total" else still_valid.get(name, 0)
        if have < usual / 2:
            text = f"{name} {have}, usual {usual:g}"
            if stored > have:
                reasons.append(f"{text}, {stored} stored offers still valid")
                low.append(name)
            else:
                notes.append(f"{text}: accepted, the stored offers have run out")
    if total < FLOOR:
        return f"only {total} offers", notes
    if not reasons:
        return None, notes
    days = {r["day"]: r for r in earlier}
    before = [days.get((today - timedelta(n)).isoformat()) for n in (1, 2)]
    if all(r and r["status"] != FETCH and all(r[name] < level[name] / 2 for name in low) for r in before):
        totals = [total] + [r["total"] for r in before]
        if min(totals) >= max(totals) * 2 / 3:
            notes.append("accepted, the third low day in a row: " + "; ".join(reasons))
            return None, notes
    return "; ".join(reasons), notes
