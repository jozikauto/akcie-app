"""The local page for the AI keys. A real server on a free port, an invented key, a temporary .env."""
import http.client
import re
import tempfile
import threading
import unittest
from pathlib import Path
from urllib.parse import urlencode

from tools import keys
from tools.localserver import HOST, LocalServer

KEY = "invented-key-1234567890"


class KeyPage(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.addCleanup(setattr, keys, "ENV", keys.ENV)
        keys.ENV = Path(folder.name) / ".env"
        self.server = LocalServer((HOST, 0), keys.Handler)
        self.addCleanup(self.server.server_close)
        self.addCleanup(self.server.shutdown)
        threading.Thread(target=self.server.serve_forever, daemon=True).start()

    def ask(self, method="GET", path="/", host=None, **form):
        port = self.server.server_address[1]
        connection = http.client.HTTPConnection(HOST, port, timeout=10)
        self.addCleanup(connection.close)
        headers = {"Host": host or f"{HOST}:{port}", "Content-Type": "application/x-www-form-urlencoded"}
        connection.request(method, path, urlencode(form) if form else None, headers)
        answer = connection.getresponse()
        return answer.status, answer.read().decode()

    def test_save_and_remove(self):
        keys.ENV.write_text("OTHER=1\n", "utf-8")
        token = re.search(r'name="token" value="([^"]+)"', self.ask()[1])[1]
        status, page = self.ask("POST", token=token, name="GROQ_API_KEY", value=KEY, do="save")
        self.assertEqual((status, KEY in page, KEY in self.ask()[1]), (200, False, False))
        self.assertEqual(keys.ENV.read_text("utf-8"), f"OTHER=1\nGROQ_API_KEY={KEY}\n")
        self.ask("POST", token=token, name="GROQ_API_KEY", value="bad\nOTHER=2 and more text", do="save")
        self.assertEqual(keys.ENV.read_text("utf-8"), f"OTHER=1\nGROQ_API_KEY={KEY}\n")
        self.ask("POST", token=token, name="GROQ_API_KEY", do="remove")
        self.assertEqual(keys.ENV.read_text("utf-8"), "OTHER=1\n")

    def test_strangers_are_refused(self):
        form = {"name": "GROQ_API_KEY", "value": KEY, "do": "save"}
        self.assertEqual(self.ask("POST", token="wrong", **form)[0], 403)
        self.assertEqual(self.ask("POST", token=keys.TOKEN, host="evil.example", **form)[0], 400)
        self.assertEqual(self.ask("POST", token=keys.TOKEN, **{**form, "name": "PATH"})[0], 403)
        self.assertEqual((self.ask(host="evil.example")[0], self.ask(path="/.env")[0]), (404, 404))
        self.assertFalse(keys.ENV.exists())


if __name__ == "__main__":
    unittest.main()
