"""Wrong small pictures are hidden, prices stay. No internet."""
import json
import sqlite3
import tempfile
import unittest
from pathlib import Path

from collector import shown


def offer(n):
    return {"id": f"o{n}", "name": f"Product {n}", "price": 1.5, "picture": {"full": f"{n}.webp", "thumb": f"{n}-t.webp", "w": 1, "h": 1}}


class Shown(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.folder = Path(folder.name)
        self.db = sqlite3.connect(":memory:")
        self.addCleanup(self.db.close)
        self.db.execute("CREATE TABLE ai_answers(question TEXT PRIMARY KEY, food TEXT, product TEXT, answer TEXT, model TEXT, day TEXT)")
        self.data = {"offers": [offer(n) for n in range(3)]}
        for n in range(3):
            (self.folder / f"{n}-t.webp").write_bytes(b"x")
        self.calls = []

    def post(self, url, headers, body):
        items = [json.loads(p["text"]) for p in body["contents"][0]["parts"] if "text" in p]
        self.calls.append(items)
        words = {"Product 0": "yes", "Product 1": "no", "Product 2": "unsure"}
        text = json.dumps({"answers": [{"item": i["item"], "answer": words[i["product"]]} for i in items]})
        return {"candidates": [{"content": {"parts": [{"text": text}]}}]}

    def run_it(self, key="k", post=None):
        shown.apply(self.data, self.folder, self.db, key, "2026-12-25", post or self.post, sleep=lambda s: None)
        return [bool(o["picture"]) for o in self.data["offers"]]

    def test_only_a_clear_no_hides(self):
        self.assertEqual(self.run_it(), [True, False, True])
        self.assertEqual([o["price"] for o in self.data["offers"]], [1.5] * 3)
        self.assertNotIn("price", json.dumps(self.calls))

    def test_asks_once_and_remembers_without_key(self):
        self.run_it()
        self.data = {"offers": [offer(n) for n in range(3)]}
        self.assertEqual(self.run_it(key=None), [True, False, True])
        self.assertEqual(len(self.calls), 1)

    def test_no_key_or_trouble_hides_nothing(self):
        self.assertEqual(self.run_it(key=None), [True] * 3)
        def broken(*args):
            self.calls.append(1)
            raise OSError
        self.assertEqual(self.run_it(post=broken), [True] * 3)
        self.assertEqual(len(self.calls), shown.MAX_TROUBLE)

    def test_forgets_ended_offers(self):
        self.run_it()
        self.data = {"offers": [offer(0)]}
        self.run_it()
        self.assertEqual(self.db.execute("SELECT count(*) FROM ai_answers").fetchone()[0], 1)


if __name__ == "__main__":
    unittest.main()
