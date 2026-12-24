"""Quality check page for this PC: python tools/check.py   (stop with Ctrl+C)

Never put this page online. It listens on 127.0.0.1 only.
"""
import argparse
import json
import os
import random
import re
import secrets
import tempfile
import threading
import time
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler
from pathlib import Path

from localserver import HOST, host_allowed, open_server, run

ROOT = Path(__file__).resolve().parent.parent
PAGE = Path(__file__).resolve().parent / "check"
RESULTS = Path(__file__).resolve().parent / "results"
CURRENT = RESULTS / "current.json"
OFFERS = ROOT / "app" / "data" / "offers.json"
SAMPLE = ROOT / "contract" / "sample-offers.json"
PICTURES = ROOT / "app" / "data" / "pictures"
PICTURE = re.compile(r"/data/pictures/([a-z0-9-]{1,80}\.webp)")  # no other path can be asked for
REJECTED = ROOT / "collector" / "data" / "rejected.json"

PER_SHOP = 10
MAX_BODY = 16 * 1024
MAX_NOTE = 1000
REASONS = ("price", "size", "unit-price", "name", "date", "condition", "category")
FILES = {
    "/": ("index.html", "text/html; charset=utf-8"),
    "/style.css": ("style.css", "text/css; charset=utf-8"),
    "/app.js": ("app.js", "text/javascript; charset=utf-8"),
}
CSP = ("default-src 'none'; script-src 'self'; style-src 'self'; connect-src 'self'; img-src 'self' data:; "
       "base-uri 'none'; form-action 'none'; frame-ancestors 'none'")


class Refused(Exception):
    def __init__(self, status, message):
        super().__init__(message)
        self.status = status


def now():
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def read_json(path):
    return json.loads(path.read_text(encoding="utf-8"))


def write_json(path, data):
    """Write to a new file first, then swap. A crash never leaves half a file."""
    path.parent.mkdir(parents=True, exist_ok=True)
    handle, name = tempfile.mkstemp(dir=path.parent, prefix=".new-", suffix=".tmp")
    try:
        with os.fdopen(handle, "w", encoding="utf-8", newline="\n") as f:
            json.dump(data, f, ensure_ascii=False, indent=1)
            f.flush()
            os.fsync(f.fileno())
        for attempt in range(5):
            try:
                os.replace(name, path)
                return
            except PermissionError:  # Windows: a virus scanner may hold the file for a moment
                if attempt == 4:
                    raise
                time.sleep(0.1)
    except BaseException:
        try:
            os.unlink(name)
        except OSError:
            pass
        raise


def usable(data):
    return (isinstance(data, dict) and isinstance(data.get("offers"), list)
            and isinstance(data.get("shops"), list) and isinstance(data.get("foods"), list))


def load_offers():
    """Return (data, file name, notice)."""
    if OFFERS.exists():
        try:
            data = read_json(OFFERS)
            if usable(data):
                if data.get("sample") is not False:
                    return data, "app/data/offers.json", "These are invented sample offers, not real ones."
                return data, "app/data/offers.json", None
            problem = "app/data/offers.json has a wrong format."
        except (OSError, ValueError, RecursionError):
            problem = "app/data/offers.json cannot be read."
    else:
        problem = "app/data/offers.json does not exist yet."
    try:
        data = read_json(SAMPLE)
    except (OSError, ValueError, RecursionError):
        data = None
    if not usable(data):
        raise Refused(500, problem + " The sample file cannot be read either.")
    return data, "contract/sample-offers.json", (
        problem + " You see invented sample offers. Do not use them to judge the quality.")


def new_sample():
    data, file, notice = load_offers()
    shops = [{"id": s["id"], "name": str(s.get("name") or s["id"])}
             for s in data["shops"] if isinstance(s, dict) and isinstance(s.get("id"), str)]
    by_shop = {s["id"]: {} for s in shops}
    for o in data["offers"]:
        if isinstance(o, dict) and isinstance(o.get("id"), str) and o.get("shop") in by_shop:
            by_shop[o["shop"]].setdefault(o["id"], o)
    chooser = random.SystemRandom()
    offers, seen = [], set()
    for s in shops:
        pool = [o for o in by_shop[s["id"]].values() if o["id"] not in seen]
        s["available"] = len(pool)
        chosen = chooser.sample(pool, min(PER_SHOP, len(pool)))
        seen.update(o["id"] for o in chosen)
        offers += chosen
    return {
        "version": 1,
        "sampleId": secrets.token_hex(8),
        "createdAt": now(),
        "file": file,
        "notice": notice,
        "lastUpdate": data.get("lastUpdate"),
        "shops": shops,
        "foods": {f["id"]: str(f.get("name")) for f in data["foods"]
                  if isinstance(f, dict) and isinstance(f.get("id"), str)},
        "offers": offers,
        "marks": {},
    }


def good_mark(m):
    return (isinstance(m, dict) and m.get("verdict") in ("correct", "wrong")
            and isinstance(m.get("reasons"), list) and all(r in REASONS for r in m["reasons"])
            and isinstance(m.get("note"), str))


def good_result(r):
    if not (isinstance(r, dict) and r.get("version") == 1 and isinstance(r.get("sampleId"), str)
            and isinstance(r.get("shops"), list) and isinstance(r.get("foods"), dict)
            and isinstance(r.get("offers"), list) and isinstance(r.get("marks"), dict)):
        return False
    if not all(isinstance(s, dict) and isinstance(s.get("id"), str) for s in r["shops"]):
        return False
    if not all(isinstance(o, dict) and isinstance(o.get("id"), str) for o in r["offers"]):
        return False
    ids = {o["id"] for o in r["offers"]}
    return all(key in ids and good_mark(m) for key, m in r["marks"].items())


def free_name(kind):
    stamp = datetime.now().strftime("%Y-%m-%d-%H%M%S")
    return RESULTS / f"{kind}-{stamp}-{secrets.token_hex(2)}.json"


class Store:
    def __init__(self):
        self.lock = threading.Lock()
        self.warning = None

    def current(self):
        """The saved sample. Makes a new one if none is there or the file is damaged."""
        try:
            saved = read_json(CURRENT)
        except FileNotFoundError:
            saved = None
        except (ValueError, RecursionError):
            saved = "damaged"
        if saved is not None:
            if good_result(saved):
                return saved
            aside = free_name("damaged")
            os.replace(CURRENT, aside)
            self.warning = ("The saved results were damaged. A new sample was started. "
                            f"The damaged file is kept as tools/results/{aside.name}.")
        fresh = new_sample()
        write_json(CURRENT, fresh)
        return fresh

    def state(self):
        with self.lock:
            result = dict(self.current())
            result["warning"] = self.warning
        try:
            data, file, _ = load_offers()
            result["newerData"] = (file, data.get("lastUpdate")) != (result.get("file"), result.get("lastUpdate"))
        except Refused:
            result["newerData"] = False
        return result

    def mark(self, body):
        verdict = body.get("verdict")
        reasons = body.get("reasons", [])
        note = body.get("note", "")
        if verdict not in ("correct", "wrong", None):
            raise Refused(400, "Unknown answer.")
        if not isinstance(reasons, list) or not all(r in REASONS for r in reasons):
            raise Refused(400, "Unknown reason.")
        if not isinstance(note, str) or len(note) > MAX_NOTE:
            raise Refused(400, f"The note is too long. The limit is {MAX_NOTE} characters.")
        try:
            note.encode("utf-8")
        except UnicodeEncodeError:
            raise Refused(400, "The note has a character that cannot be saved.") from None
        with self.lock:
            result = self.current()
            self.same_sample(result, body)
            offer = body.get("id")
            if not isinstance(offer, str) or offer not in {o["id"] for o in result["offers"]}:
                raise Refused(404, "This offer is not in the sample.")
            if verdict is None:
                result["marks"].pop(offer, None)
            else:
                wrong = verdict == "wrong"
                result["marks"][offer] = {
                    "verdict": verdict,
                    "reasons": [r for r in REASONS if r in reasons] if wrong else [],
                    "note": note if wrong else "",
                    "at": now(),
                }
            write_json(CURRENT, result)
            return {"mark": result["marks"].get(offer)}

    def new(self, body):
        with self.lock:
            old = self.current()
            self.same_sample(old, body)
            fresh = new_sample()
            if old["marks"]:
                write_json(free_name("check"), old)
            write_json(CURRENT, fresh)
            self.warning = None
            return {"sampleId": fresh["sampleId"]}

    @staticmethod
    def same_sample(result, body):
        if body.get("sampleId") != result["sampleId"]:
            raise Refused(409, "Another sample is open now. Reload this page.")


def rejected():
    try:
        data = read_json(REJECTED)
    except FileNotFoundError:
        return {"found": False}
    except (OSError, ValueError, RecursionError):
        return {"found": True, "problem": "collector/data/rejected.json cannot be read."}
    if not (isinstance(data, dict) and isinstance(data.get("rejected"), list)):
        return {"found": True, "problem": "collector/data/rejected.json has a wrong format."}
    return {"found": True, "generatedAt": data.get("generatedAt"),
            "rejected": [r for r in data["rejected"] if isinstance(r, dict)]}


STORE = Store()


class Handler(BaseHTTPRequestHandler):
    timeout = 20

    def log_message(self, *args):
        pass

    def reply(self, status, body, kind="application/json; charset=utf-8"):
        if not isinstance(body, bytes):
            body = json.dumps(body, ensure_ascii=True).encode("ascii")
        self.send_response(status)
        for name, value in (("Content-Type", kind), ("Content-Length", str(len(body))),
                            ("Cache-Control", "no-store"), ("Content-Security-Policy", CSP),
                            ("X-Content-Type-Options", "nosniff"), ("Referrer-Policy", "no-referrer"),
                            ("Cross-Origin-Resource-Policy", "same-origin")):
            self.send_header(name, value)
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(body)

    def guarded(self, action):
        try:
            if not host_allowed(self):
                raise Refused(403, "Wrong host.")
            action()
        except Refused as error:
            self.reply(error.status, {"error": str(error)})
        except (ConnectionError, TimeoutError):
            self.close_connection = True
        except OSError as error:
            print(f"File problem: {error}", flush=True)
            self.reply(500, {"error": "Not saved. A file in tools/results/ cannot be read or written."})

    def do_GET(self):
        self.guarded(self.get)

    do_HEAD = do_GET

    def get(self):
        path = self.path.split("?")[0]
        if path in FILES:
            name, kind = FILES[path]
            self.reply(200, (PAGE / name).read_bytes(), kind)
        elif match := PICTURE.fullmatch(path):
            try:
                body = (PICTURES / match[1]).read_bytes()
            except OSError:
                raise Refused(404, "Not found.") from None
            self.reply(200, body, "image/webp")
        elif path == "/api/state":
            self.reply(200, STORE.state())
        elif path == "/api/rejected":
            self.reply(200, rejected())
        else:
            raise Refused(404, "Not found.")

    def do_POST(self):
        self.guarded(self.post)

    def post(self):
        body = self.read_body()
        # Browsers always say which website a POST comes from. Only our own page may post.
        if self.headers.get_all("Origin") != [f"http://{self.headers['Host'].lower()}"]:
            raise Refused(403, "Only the check page itself may save results.")
        if self.headers.get("Sec-Fetch-Site", "same-origin") != "same-origin":
            raise Refused(403, "Only the check page itself may save results.")
        if self.headers.get("Content-Type", "").split(";")[0].strip().lower() != "application/json":
            raise Refused(415, "Only JSON is accepted.")
        try:
            data = json.loads(body.decode("utf-8"))
        except (ValueError, RecursionError):
            raise Refused(400, "This is not valid JSON.") from None
        if not isinstance(data, dict):
            raise Refused(400, "A JSON object is expected.")
        if self.path == "/api/mark":
            self.reply(200, STORE.mark(data))
        elif self.path == "/api/new":
            self.reply(200, STORE.new(data))
        else:
            raise Refused(404, "Not found.")

    def read_body(self):
        length = self.headers.get("Content-Length", "")
        if "Transfer-Encoding" in self.headers or not (length.isascii() and length.isdigit()):
            raise Refused(411, "The size is missing.")
        if len(length) > 12 or int(length) > MAX_BODY:
            # Read and drop a little, so the sender can still see our answer.
            left = min(int(length[:12]), 1024 * 1024)
            while left > 0:
                part = self.rfile.read(min(left, 65536))
                if not part:
                    break
                left -= len(part)
            raise Refused(413, "Too much data.")
        return self.rfile.read(int(length))


def main():
    parser = argparse.ArgumentParser(description="Open the quality check page on this PC only.")
    parser.add_argument("--port", type=int, default=8090)
    server = open_server(Handler, parser.parse_args().port)
    print(f"Check page: http://{HOST}:{server.server_address[1]}/", flush=True)
    print("Only this PC can open it. Stop with Ctrl+C.", flush=True)
    run(server)


if __name__ == "__main__":
    main()
