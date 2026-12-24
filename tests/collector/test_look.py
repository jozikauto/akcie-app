import json
import sqlite3
import tempfile
import unittest
from pathlib import Path

from collector import look, store


def offer(n, shop="lidl", picture=True, **conditions):
    return {"id": f"o{n}", "shop": shop, "validFrom": "2026-12-16", "validTo": "2026-12-27", "name": f"Maslo {n}", "price": 1.5 + n,
            "picture": {"full": f"data/pictures/o{n}.webp"} if picture else None,
            "conditions": {"card": False, "coupon": False, "minPieces": None, **conditions}}


class Web:
    """Answers like Gemini: `says` maps a product name to the word."""
    def __init__(self, says=None, fail=0, more=None):
        self.says, self.fail, self.asked, self.more = says or {}, fail, [], more or {}

    def __call__(self, url, headers, body):
        if self.fail:
            self.fail -= 1
            raise OSError("secret-key in the text")
        items = [json.loads(p["text"]) for p in body["contents"][0]["parts"] if "text" in p]
        self.asked += [i["product"] for i in items]
        answers = [{"item": i["item"], "price": 0.01, "answer": "none", "only_day": "", "pieces": 1,
                    **self.more.get(i["product"], {}), **({"answer": self.says[i["product"]]} if i["product"] in self.says else {})} for i in items]
        return {"candidates": [{"content": {"parts": [{"text": json.dumps({"answers": answers})}]}}]}


class Look(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.app = Path(temp.name)
        (self.app / "data/pictures").mkdir(parents=True)
        for n in range(12):
            (self.app / f"data/pictures/o{n}.webp").write_bytes(b"picture")
        self.db = sqlite3.connect(":memory:")
        self.db.executescript(store.SCHEMA)
        self.addCleanup(self.db.close)

    def go(self, offers, web, key="secret-key"):
        look.apply({"shops": [], "offers": offers}, self.app, self.db, key, "2026-12-24", web, sleep=lambda s: None)
        return [(o["conditions"]["card"], o["conditions"]["coupon"], o["conditionsSure"]) for o in offers]

    def test_answers_only_add_conditions_and_never_touch_prices(self):
        offers = [offer(0), offer(1), offer(2), offer(3), offer(4, card=True), offer(5, picture=False),
                  offer(6, "kaufland"), offer(7)]
        web = Web({"Maslo 1": "card", "Maslo 2": "coupon", "Maslo 3": "unsure", "Maslo 6": "purchase", "Maslo 7": "purchase"})
        self.assertEqual(self.go(offers, web), [
            (False, False, True), (True, False, True), (False, True, True), (False, False, False),
            (True, False, True), (False, False, False), (True, False, True), (False, False, False)])
        self.assertEqual([o["price"] for o in offers], [1.5 + n for n in range(8)])
        self.assertIn("Maslo 4", web.asked)      # it can still be for one day only

    def test_every_picture_is_asked_once_and_old_answers_go(self):
        web = Web({"Maslo 9": "card"})
        self.go([offer(n) for n in range(12)], web)
        self.assertEqual(len(web.asked), 12)
        again = self.go([offer(8), offer(9)], web, key=None)
        self.assertEqual((len(web.asked), again), (12, [(False, False, True), (True, False, True)]))
        self.assertEqual(self.db.execute("SELECT count(*) FROM ai_answers").fetchone()[0], 2)
        changed = {**offer(9), "price": 0.99}
        self.assertEqual(self.go([changed], None, key=None), [(False, False, False)])

    def test_one_day_and_pieces(self):
        more = {"Maslo 0": {"only_day": "18.12."}, "Maslo 1": {"only_day": "24. 12."}, "Maslo 2": {"only_day": "5.1."},
                "Maslo 3": {"only_day": "soon", "pieces": 99}, "Maslo 4": {"pieces": 3}, "Maslo 5": {"pieces": 3}}
        data = {"shops": [{"id": "lidl", "offerCount": 6}], "offers": [offer(n) for n in range(5)] + [offer(5, minPieces=2)]}
        look.apply(data, self.app, self.db, "k", "2026-12-24", Web(more=more), sleep=lambda s: None)
        self.assertEqual([(o["id"], o["validFrom"][5:], o["validTo"][5:], o["conditions"]["minPieces"]) for o in data["offers"]], [
            ("o1", "12-24", "12-24", None), ("o2", "12-16", "12-27", None), ("o3", "12-16", "12-27", None),
            ("o4", "12-16", "12-27", 3), ("o5", "12-16", "12-27", 2)])
        self.assertEqual(data["shops"][0]["offerCount"], 5)

    def test_trouble_leaves_offers_unsure_and_hides_the_key(self):
        with self.assertLogs("collector", "WARNING") as logs:
            self.assertEqual(self.go([offer(1)], Web(fail=99)), [(False, False, False)])
        self.assertNotIn("secret-key", "".join(logs.output))
        self.assertEqual(self.go([offer(1)], Web(fail=1)), [(False, False, True)])
        self.assertEqual(self.go([offer(2)], lambda *a: {"odd": 1}), [(False, False, False)])


if __name__ == "__main__":
    unittest.main()
