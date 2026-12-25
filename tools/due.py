"""Is one of the three daily updates still missing? Prints "yes" or "no". Used by .github/workflows/daily.yml.

GitHub sometimes starts scheduled work late or not at all. So the workflow looks often, and this file decides
whether the sources may be contacted: once for every start time, never sooner than 3 hours after the last good
update, and not again after MAX_FAILURES failed runs for the same start time.

    python -m tools.due [the last failed runs, as JSON from "gh run list --json createdAt"]
"""
from __future__ import annotations

import json
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

OFFERS = Path(__file__).resolve().parent.parent / "app" / "data" / "offers.json"
START_HOURS = (4, 10, 16)       # UTC, so 5, 11 and 17 o'clock in Slovakia in winter
PAUSE = timedelta(hours=3)
MAX_FAILURES = 2


def start_time(now: datetime) -> datetime:
    """The newest start time that has already come."""
    day = now.replace(hour=0, minute=0, second=0, microsecond=0)
    return max(t for d in (day - timedelta(1), day) for h in START_HOURS if (t := d + timedelta(hours=h)) <= now)


def moment(text: str) -> datetime:
    return datetime.fromisoformat(text.replace("Z", "+00:00"))


def is_due(now: datetime, last: datetime | None, failures: list = ()) -> bool:
    start = start_time(now)
    if sum(f >= start for f in failures) >= MAX_FAILURES:
        return False
    return last is None or (last < start and now - last >= PAUSE)


def last_update(path: Path = OFFERS) -> datetime | None:
    try:
        data = json.loads(path.read_text("utf-8"))
        return None if data["sample"] else moment(data["lastUpdate"])
    except (OSError, ValueError, KeyError, TypeError):
        return None


def main(argv: list) -> int:
    try:
        failures = [moment(run["createdAt"]) for run in json.loads(argv[0])] if argv else []
    except (ValueError, KeyError, TypeError):
        failures = []
    print("yes" if is_due(datetime.now(timezone.utc), last_update(), failures) else "no")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
