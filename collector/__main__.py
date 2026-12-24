"""Command line: python -m collector run | export | pictures"""
from __future__ import annotations

import argparse
import logging
import sys
from functools import partial
from pathlib import Path

from . import config, pictures, pipeline
from .pages import Pages
from .sources import cenyslovensko
from .sources.kdejeakcia import KdeJeAkcia, RawFolder
from .util import bratislava_date, utc_now


def main(argv: list | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m collector")
    commands = parser.add_subparsers(dest="command", required=True)
    run = commands.add_parser("run", help="fetch, check, store, export, pictures, dump")
    run.add_argument("--from-raw", metavar="DIR", type=Path, help="use saved answers, no network")
    run.add_argument("--resume", action="store_true", help="do not ask again for pages already saved today")
    commands.add_parser("export", help="rebuild offers.json from the database, no network")
    fill = commands.add_parser("pictures", help="make missing pictures for the existing offers.json, prices are not fetched")
    fill.add_argument("--offline", action="store_true", help="use only leaflet pages already on this PC")
    args = parser.parse_args(argv)

    moment = utc_now()
    day = bratislava_date(moment).isoformat()
    log = logging.getLogger("collector")
    log.setLevel(logging.DEBUG)
    screen = logging.StreamHandler()
    screen.setLevel(logging.INFO)
    logs = config.DATA / "logs"
    logs.mkdir(parents=True, exist_ok=True)
    detail = logging.FileHandler(logs / f"{day}.log", encoding="utf-8")
    for handler in (screen, detail):
        handler.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(message)s"))
        log.addHandler(handler)
    paths = pipeline.Paths()
    try:
        if args.command == "export":
            return pipeline.export_only(moment, paths)
        offline = args.offline if args.command == "pictures" else bool(args.from_raw)
        pages = Pages(paths.pages, pictures.SECONDS, offline=offline)
        if args.command == "pictures":
            return pipeline.pictures_only(paths, pages, day)
        if args.from_raw:
            if not args.from_raw.is_dir():
                parser.error("--from-raw needs an existing folder")
            source, folder = RawFolder(args.from_raw), args.from_raw
        else:
            folder = config.DATA / "raw" / day
            source = KdeJeAkcia(folder, resume=args.resume)
        second = partial(cenyslovensko.load, folder / "second", offline=bool(args.from_raw))
        return pipeline.run(source, moment, paths, pages=pages, second=second)
    except Exception:
        log.exception("unexpected error, nothing was exported")
        return pipeline.FAILED


if __name__ == "__main__":
    sys.exit(main())
