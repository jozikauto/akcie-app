"""Start the app on this PC: python tools/serve.py   (stop with Ctrl+C)"""
import argparse
from http.server import SimpleHTTPRequestHandler
from pathlib import Path

from localserver import HOST, host_allowed, open_server, run

ROOT = Path(__file__).resolve().parent.parent
# Only these folders are served. Files such as .env stay out of reach.
SERVED = (ROOT / "app", ROOT / "contract")


class Handler(SimpleHTTPRequestHandler):
    extensions_map = {
        ".html": "text/html; charset=utf-8",
        ".css": "text/css; charset=utf-8",
        ".js": "text/javascript; charset=utf-8",
        ".mjs": "text/javascript; charset=utf-8",
        ".json": "application/json; charset=utf-8",
        ".webmanifest": "application/manifest+json; charset=utf-8",
        ".txt": "text/plain; charset=utf-8",
        ".svg": "image/svg+xml",
        ".png": "image/png",
        ".webp": "image/webp",
        ".ico": "image/x-icon",
        ".woff2": "font/woff2",
        "": "application/octet-stream",
    }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=str(ROOT), **kwargs)

    def send_head(self):
        if not host_allowed(self):
            self.send_error(403, "Wrong host")
            return None
        if self.path.split("?")[0] in ("/", "/app"):
            query = self.path.partition("?")[2]
            self.send_response(302)
            self.send_header("Location", "/app/" + ("?" + query if query else ""))
            self.send_header("Content-Length", "0")
            self.end_headers()
            return None
        try:
            target = Path(self.translate_path(self.path)).resolve()
            allowed = any(target.is_relative_to(folder) for folder in SERVED)
        except (OSError, ValueError):
            allowed = False
        if not allowed:
            self.send_error(404, "Not found")
            return None
        # Always send the whole file, never "not changed".
        del self.headers["If-Modified-Since"]
        return super().send_head()

    def list_directory(self, path):
        self.send_error(404, "Not found")
        return None

    def end_headers(self):
        self.send_header("Cache-Control", "no-cache")
        self.send_header("X-Content-Type-Options", "nosniff")
        super().end_headers()


def main():
    parser = argparse.ArgumentParser(description="Start the app on this PC only.")
    parser.add_argument("--port", type=int, default=8080)
    server = open_server(Handler, parser.parse_args().port)
    print(f"App: http://{HOST}:{server.server_address[1]}/app/", flush=True)
    print("Only this PC can open it. Stop with Ctrl+C.", flush=True)
    run(server)


if __name__ == "__main__":
    main()
