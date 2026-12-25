"""A private page on this computer for saving the AI keys into the file .env.

Run:  python tools/keys.py      then open http://127.0.0.1:8091
A saved key is never shown again, never logged and never sent anywhere by this page.
"""
from __future__ import annotations

import html
import os
import re
import secrets
import sys
from http.server import BaseHTTPRequestHandler
from pathlib import Path
from urllib.parse import parse_qs

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from collector.util import atomic_write_text  # noqa: E402
from tools.localserver import HOST, LocalServer, host_allowed, run  # noqa: E402

ENV = Path(__file__).resolve().parent.parent / ".env"
PORT = 8091
KEYS = {"GEMINI_API_KEY": ("Gemini key", "https://aistudio.google.com/apikey"),
        "GROQ_API_KEY": ("Groq key (backup, not required)", "https://console.groq.com/keys")}
TOKEN = secrets.token_urlsafe(24)       # only a form from this page may save something


def saved(text: str) -> set:
    pairs = (line.split("=", 1) for line in text.splitlines() if "=" in line)
    return {name.strip() for name, value in pairs if value.strip()}


def with_key(text: str, name: str, value: str) -> str:
    """The text of .env with one key set. An empty value removes the key. Other lines stay."""
    lines = [line for line in text.splitlines() if line.split("=", 1)[0].strip() != name]
    if value:
        lines.append(f"{name}={value}")
    return "\n".join(lines) + "\n" if lines else ""


def good_key(value: str) -> bool:
    return re.fullmatch(r"[A-Za-z0-9_.\-]{20,300}", value) is not None


def page(message: str = "") -> bytes:
    have = saved(ENV.read_text("utf-8-sig")) if ENV.exists() else set()
    forms = "".join(
        f'<form method="post"><h2>{html.escape(label)}</h2><p>{"✔ Saved" if name in have else "Not saved yet"}. '
        f'<a href="{url}" target="_blank" rel="noreferrer">Get a key</a></p>'
        f'<input type="hidden" name="token" value="{TOKEN}"><input type="hidden" name="name" value="{name}">'
        f'<input type="password" name="value" aria-label="{html.escape(label)}" placeholder="Paste the key here" autocomplete="off">'
        f'<p><button name="do" value="save">Save</button> <button name="do" value="remove">Remove</button></p></form>'
        for name, (label, url) in KEYS.items())
    return ('<!doctype html><html lang="en"><meta charset="utf-8"><title>AI keys</title><style>body{font:18px/1.5 system-ui;'
            'max-width:34rem;margin:2rem auto;padding:0 1rem;color:#12241C}input{font:inherit;width:100%;padding:.7rem;'
            'box-sizing:border-box}button{font:inherit;padding:.6rem 1.2rem}form{border-top:2px solid #8AA195}</style>'
            f'<h1>AI keys</h1><p role="status"><strong>{html.escape(message)}</strong></p><p>The keys stay in the file .env on '
            f'this computer. They do not go to GitHub or into the chat.</p>{forms}</html>').encode()


class Handler(BaseHTTPRequestHandler):
    timeout = 20                        # Chrome opens spare connections that stay silent

    def answer(self, status: int, body: bytes) -> None:
        self.send_response(status)
        for name, value in (("Content-Type", "text/html; charset=utf-8"), ("Content-Length", str(len(body))),
                            ("Cache-Control", "no-store"), ("X-Content-Type-Options", "nosniff"), ("X-Frame-Options", "DENY"), ("Referrer-Policy", "no-referrer"),
                            ("Content-Security-Policy", "default-src 'none'; style-src 'unsafe-inline'; form-action 'self'")):
            self.send_header(name, value)
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self) -> None:
        good = host_allowed(self) and self.path == "/"
        self.answer(200 if good else 404, page() if good else b"Not found")

    def do_POST(self) -> None:
        size = self.headers.get("Content-Length", "")
        if not (size.isascii() and size.isdigit() and len(size) < 6) or int(size) > 4000:
            return self.answer(400, b"Bad request")
        body = self.rfile.read(int(size))       # read it before any refusal, else the connection may break before the answer
        if not host_allowed(self):
            return self.answer(400, b"Bad request")
        form = {k: v[0].strip() for k, v in parse_qs(body.decode("utf-8", "replace")).items()}
        name, value = form.get("name"), form.get("value", "")
        if not secrets.compare_digest(form.get("token", "").encode(), TOKEN.encode()) or name not in KEYS:
            return self.answer(403, page("The page was old. Please try again."))
        remove = form.get("do") == "remove"
        if not remove and not good_key(value):
            return self.answer(200, page("This does not look like a key. Nothing was changed."))
        old = ENV.read_text("utf-8-sig") if ENV.exists() else ""
        atomic_write_text(ENV, with_key(old, name, "" if remove else value))
        os.chmod(ENV, 0o600)            # on a shared Linux or Mac computer only the owner may read it
        return self.answer(200, page("The key was removed." if remove else "The key was saved. You can close this page."))

    def log_message(self, *args) -> None:
        pass


if __name__ == "__main__":
    try:
        server = LocalServer((HOST, PORT), Handler)
    except OSError:
        raise SystemExit(f"Port {PORT} is busy. Is this page already open in another window?") from None
    print(f"Open http://{HOST}:{PORT}   (stop with Ctrl+C)", flush=True)
    run(server)
