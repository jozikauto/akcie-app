"""Tests of the collector. No network: every web call is a fake or a saved answer."""
import json
import logging
import sqlite3
import tempfile
import unittest
import urllib.error
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

from collector import ai, config, export, guard, pipeline, rules, store
from collector.parse_text import read
from collector.sources.base import FetchResult, RawOffer
from collector.sources.kdejeakcia import MIN_INTERVAL, Blocked, KdeJeAkcia, RawFolder, parse, read_answer
from collector.util import atomic_write_text, bratislava_date

FIXTURES = Path(__file__).with_name("fixtures")
TODAY = date(2026, 12, 24)
NOON = datetime(2026, 12, 24, 11, tzinfo=timezone.utc)
FOODS = config.load_foods()
logging.getLogger("collector").addHandler(logging.NullHandler())
logging.getLogger("collector").propagate = False


def raw(name="Maslo", description="250 g", price=1.99, shop="lidl", slug="maslo", unit=None, start="2026-12-21",
        end="2026-12-27", **more):
    return RawOffer(slug=slug, shop=shop, name=name, description=description, price=price, unit=unit,
                    valid_from=start, valid_to=end, **more)


def one(*args, **kwargs):
    """The single good offer made from one raw offer."""
    good, bad = rules.process([raw(*args, **kwargs)], TODAY, FOODS)
    assert len(good) == 1, [b.reason for b in bad]
    return good[0]


def why(*args, **kwargs):
    good, bad = rules.process([raw(*args, **kwargs)], TODAY, FOODS)
    assert not good, good
    return bad[0].reason if bad else None


class UnitPrices(unittest.TestCase):
    def check(self, text, price, expected, unit="", source=None, per=None, size=False):
        seen = read("", text, unit, price, source, per)
        got = None if seen.unit_price is None else (seen.unit_price, seen.per, seen.unit_source)
        self.assertEqual(got, expected, text)
        if size is not False:
            self.assertEqual(seen.size, size, text)
        return seen

    def test_printed(self):
        self.check("200 g (=1 kg 4,45)", .89, (4.45, "kg", "source"), size="200 g")
        self.check("Tradičná kvalita · 1 kg = 5,40 €", 1.35, (5.4, "kg", "source"), "250 g", size="250 g")
        self.check("1 kg = 7,560 €", 1.89, (7.56, "kg", "source"), "250 g")
        self.check("11,120€/kg", 1.39, (11.12, "kg", "source"), "125 g")
        self.check("20 g (100 g = 6,45)", 1.29, (64.5, "kg", "source"), "20 g")
        self.check("1,5 l (=11 0,26) + záloh za obal 0,15", .39, (.26, "l", "source"), size="1,5 l")
        self.check("500 ml (=1 l=10,38)", 5.19, (10.38, "l", "source"), "500 ml")
        self.check("400 g · 1 kg = 8,725 €", 3.49, (8.73, "kg", "source"))

    def test_calculated(self):
        self.check("6 x 1,5 l", 3.6, (.4, "l", "calculated"), size="6 × 1,5 l")
        self.check("10 ks", 1.89, (.19, "ks", "calculated"), size="10 ks")
        self.check("8 x 125 g = 1 kg", 16.99, (16.99, "kg", "calculated"), size="8 × 125 g")
        self.check("kus", .29, (.29, "ks", "calculated"), size="1 ks")
        self.check("Balené 1 kg", 5.49, (5.49, "kg", "calculated"), size="1 kg")

    def test_price_for_a_part(self):
        self.check("bal.: 40× 250 g, 250 g cena za 250 g od", 1.25, (5, "kg", "source"), "250 g", 5, "kg", "250 g")
        self.check("cca 750g balené · cena za 100g", 1.39, (13.9, "kg", "source"), "13,90 €/kg", size="100 g")
        self.check("cca 1450g balené", 2.65, (2.65, "kg", "source"), "2,65 €/kg", size="1 kg")
        self.check("250 g · cena za 1 ks", 1, (4, "kg", "calculated"), size="250 g")

    def test_ranges(self):
        self.check("2 druhy od 40 g do 50 g · 1 kg = od 31,80 € do 39,75 €", 1.59, None, size="40 – 50 g")
        self.check("470/485 g rôzne druhy (1 kg = 4,23/4,10)", 1.99, (4.23, "kg", "source"), size="470 – 485 g")
        self.check("rôzne druhy 180 - 200 g (=1 kg od 24,95)", 4.99, None)
        self.check("25 - 35 g", 1.19, None)

    def test_drained_weight(self):
        self.check("pevný podiel 480 g (=1 kg 3,31)", 1.59, (3.31, "kg", "source"), "820 g", 1.94, "kg", "820 g")
        self.check("(100 g = 0,53/PP)", .85, (5.3, "kg", "source"), "400 g", 2.13, "kg")
        self.check("pevný podiel 90 g", .99, (11, "kg", "calculated"), "125 g", 7.92, "kg")

    def test_unsure_is_none(self):
        self.check("250 g", 1, None, "250 g", 9.9, "kg")                    # source contradicts the size
        self.check("balené 500 g · 1 kg = 2,180 €", .99, None)              # printed price contradicts
        self.check("1. 10 x 16,5 g 2. 5 x 10 g", 2.79, None)
        self.check("", 2.79, None)
        self.check("100 g vyrobených zo 126 g mäsa", .59, (5.9, "kg", "source"), "100 g", 5.9, "kg", "100 g")


class Conditions(unittest.TestCase):
    def test_card_price_must_fit_the_shown_price(self):
        text = "fileta cena za 100 g (=1 kg KC: 12,90 / A: 13,90) *"
        card, normal = read("", text, "", 1.29, None, None), read("", text, "", 1.39, None, None)
        self.assertEqual((card.card, card.unit_price), (True, 12.9))
        self.assertEqual((normal.card, normal.unit_price), (False, 13.9))
        text = "200 g (100 g = 0,28) (LP: 100 g = 0,24)"
        self.assertTrue(read("", text, "200 g", .48, None, None).card)
        self.assertFalse(read("", text, "200 g", .55, None, None).card)
        self.assertEqual(read("", "200 g (=1 kg KC: 9,00 / A: 10,00)", "", 5, None, None).problem, "unclear-condition")

    def test_words(self):
        self.assertTrue(one(description="250 g · iba s kartou Lidl Plus").card)
        self.assertTrue(one(description="250 g · s kartou 1,99 €").card)
        self.assertFalse(one(description="250 g · s kartou 1,49 €").card)
        self.assertTrue(one(description="250 g · cena s kupónom").coupon)
        self.assertTrue(one(description="250 g · s nákupnou kartou", shop="coop").card)

    def test_pieces(self):
        for text, pieces in (("250 g · cena za 1 ks pri kúpe od 2 ks", 2), ("250 g · 2+1 KÚPTE 3 ZAPLAŤTE 2", 3),
                             ("250 g · 1+1", 2), ("Cena platí pri kúpe 2 kusov Cena za 1 kus pri kúpe 1 kusa 1.59", 2),
                             ("150 g + 30 g zadarmo", None), ("3 x 0,7 l", None), ("pri kúpe 1 ks", None)):
            self.assertEqual(read("", text, "", 1, None, None).min_pieces, pieces, text)

    def test_two_prices_on_one_picture(self):
        url = "https://kdejeakcia.sk/letaky/x#strana-1~1,2,3,4"
        pair = [raw("Banány", "", p, "kaufland", "banany", "1 kg", leaflet_url=url) for p in (.69, 1.09)]
        good, _ = rules.process(pair, TODAY, FOODS)
        self.assertEqual({o.price: o.card for o in good}, {.69: True, 1.09: False})
        for r in pair:
            r.shop = "coop"
        good, bad = rules.process(pair, TODAY, FOODS)
        self.assertEqual(([o.price for o in good], [b.reason for b in bad]), ([1.09], ["unclear-condition"]))


class Filtering(unittest.TestCase):
    def test_socks_are_not_flour(self):
        result = RawFolder(FIXTURES).fetch(["hladka-muka"])
        good, bad = rules.process(result.offers, TODAY, FOODS)
        self.assertEqual([(b.name, b.reason) for b in bad], [("Dámske podkolienky", "not-food")])
        self.assertEqual(good[0].foods, ["hladka-muka", "polohruba-muka", "hruba-muka"])

    def test_wrong_category(self):
        for name, text, slug in (("Kinder Surprise", "čokoládové vajíčko 20 g", "vajcia"),
                                 ("FRESH Lupienky", "Soľ, Paprika, Slanina 150 g", "slanina"),
                                 ("Arašidové maslo", "350 g", "maslo"), ("Tullamore Dew", "honey 0,7 l", "med"),
                                 ("Čokoládová nátierka", "750 g", "pasteta")):
            self.assertEqual(why(name, text, slug=slug), "wrong-category", name)
        self.assertEqual(why("Obložená misa", "700 g syr", slug="syr"), "gift-set")
        self.assertEqual(why("Brit", "Kura-srdcia pre psov 400 g", slug="kura"), "not-food")

    def test_kept(self):
        for name, text, food in (("Vajcia", "10ks M/L", "vajcia"), ("Kivi", "kus", "kiwi"),
                                 ("Tatranské mlieko", "čerstvé 3,6% 1 l", "mlieko"),
                                 ("Hovädzia falošná sviečková", "150 g", "hovadzie-maso"),
                                 ("Kapusta", "kvasená biela 1 kg", "kysla-kapusta")):
            self.assertIn(food, one(name, text).foods, name)

    def test_names(self):
        self.assertEqual(one("Rajo", "Tradičné maslo 82 %, 250 g · Do vypredania zásob").name, "Tradičné maslo 82 % Rajo")
        self.assertEqual(one("bape", "Maslo 82 % · 200 g (=1 kg 4,45)", .89).name, "Maslo 82 % bape")
        self.assertEqual(one("Budiš", "minerálna voda · viac druhov · 1,5 l", .39).name, "Minerálna voda Budiš")
        self.assertEqual(one("Rajo smotana", "kyslá, 14 % · 375 g", .99).name, "Rajo smotana, kyslá, 14 %")
        self.assertEqual(one("Bravčové plece", "údené rolované 100g", .55).name, "Bravčové plece, údené")

    def test_prices(self):
        for price in (0, -1, None, "1,99", True, float("nan")):
            self.assertEqual(why(price=price), "bad-price", price)
        self.assertEqual(why(price=49), "price-outlier")
        self.assertEqual(why(price=1.99, original_price=30), "price-outlier")
        self.assertEqual(one(price=1.209, original_price=1.0).price, 1.209)
        self.assertIsNone(one(price=1.209, original_price=1.0).original_price)

    def test_dates(self):
        self.assertEqual(why(start="2026-12-27", end="2026-12-21"), "bad-date")
        self.assertEqual(why(start="2026-01-01", end="2026-12-31"), "bad-date")
        self.assertEqual(why(start=None), "bad-date")
        self.assertEqual(why(end="2026-02-30"), "bad-date")
        self.assertIsNone(why(end="2026-12-23"))                            # over: hidden without a report
        self.assertEqual(one(end="2026-12-24").valid_to, "2026-12-24")      # the last day still counts

    def test_missing_fields_and_foreign_shops(self):
        good, bad = rules.process([RawOffer("maslo"), raw(shop="neznamy"), raw(name=None, description=None)], TODAY, FOODS)
        self.assertEqual((good, [b.reason for b in bad]), ([], ["wrong-category"]))

    def test_links(self):
        for url in ("javascript:alert(1)", "https://evil.example/kdejeakcia.sk", "http://kdejeakcia.sk/x", 5,
                    "https://kdejeakcia.sk@evil.example/"):
            self.assertIsNone(one(leaflet_url=url).leaflet_url)


class Duplicates(unittest.TestCase):
    def test_merge_foods_and_pages(self):
        offers = [raw("Eidam 45 %", "250 g", 2, slug="syr", leaflet_url="https://kdejeakcia.sk/a#1"),
                  raw("Eidam 45 %", "250 g", 2, slug="eidam", leaflet_url="https://kdejeakcia.sk/a#1"),
                  raw("Eidam 45 %", "balenie 250 g", 2, slug="syr", leaflet_url="https://kdejeakcia.sk/a#9")]
        good, _ = rules.process(offers, TODAY, FOODS)
        self.assertEqual([o.foods for o in good], [["eidam", "syr"]])
        again, _ = rules.process(offers[::-1], TODAY, FOODS)
        self.assertEqual(good[0].id, again[0].id)

    def test_different_products_stay(self):
        good, _ = rules.process([raw("Maslo", "250 g"), raw("Maslo", "200 g"), raw("Maslo", "250 g", 2.5),
                                 raw("Maslo", "250 g", shop="billa")], TODAY, FOODS)
        self.assertEqual(len(good), 4)


class Database(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.dir = Path(folder.name)
        self.db = store.open_db(self.dir / "a.db", self.dir / "history.sql")
        self.addCleanup(lambda: self.db.close())

    def add(self, *raws, day=TODAY):
        good, bad = rules.process(list(raws), day, FOODS)
        self.assertFalse(bad)
        store.save_offers(self.db, good, day)
        return good

    def past(self, day=TODAY):
        current = store.rows(self.db, "current = 1")
        return [store.histories(self.db, current)[o["id"]] for o in current]

    def period(self, price, start, end, **more):
        self.add(raw(price=price, start=start, end=end, **more), day=date.fromisoformat(start))

    def test_history(self):
        self.period(2.49, "2026-11-02", "2026-11-08")
        self.period(2.29, "2026-12-01", "2026-12-06")
        self.add(raw(price=1.99))
        self.assertEqual(self.past(), [{"direction": "lower", "previousPrice": 2.29, "previousValidTo": "2026-12-06"}])
        self.add(raw(price=2.29))
        self.assertEqual(self.past()[0]["direction"], "same")
        self.add(raw(price=2.5))
        self.assertEqual(self.past()[0]["direction"], "higher")

    def test_no_invented_history(self):
        self.add(raw())
        self.assertEqual(self.past(), [None])                       # nothing earlier
        self.add(raw(), day=TODAY + timedelta(1))
        self.assertEqual(self.past(), [None])                       # the same offer seen again
        self.period(2.29, "2026-12-15", "2026-12-22")
        self.add(raw())
        self.assertEqual(self.past(), [None])                       # overlapping
        self.period(1.5, "2026-12-01", "2026-12-06", description="200 g")
        self.period(1.5, "2026-12-01", "2026-12-06", shop="billa")
        self.period(1.5, "2026-12-01", "2026-12-06", description="250 g · iba s kartou")
        self.add(raw())
        self.assertEqual(self.past(), [None])                       # other size, shop, condition

    def test_ambiguous_history(self):
        self.period(2.29, "2026-12-01", "2026-12-06")
        self.period(2.49, "2026-12-01", "2026-12-06")
        self.add(raw())
        self.assertEqual(self.past(), [None])
        self.period(3, "2026-12-01", "2026-12-06", description="")
        self.add(raw(description=""))
        self.assertEqual(self.past(), [None])                       # size unknown

    def test_twice_a_day(self):
        self.add(raw())
        self.db.commit()
        before = store.dump_text(self.db)
        self.add(raw())
        self.assertEqual(store.dump_text(self.db), before)
        self.add(raw(), day=TODAY + timedelta(2))
        row = store.rows(self.db, "1")[0]
        self.assertEqual((row["first_seen"], row["last_seen"]), ("2026-12-24", "2026-12-26"))

    def test_dump_and_restore(self):
        self.add(raw("Maslo 'x'); DROP TABLE offers;--", "250 g"), raw("Vajcia", "10 ks"))
        store.save_run(self.db, "2026-12-24", "2026-12-24T11:00:00Z", "ok", None, {"lidl": 2})
        self.db.execute("INSERT INTO ai_answers VALUES('q','maslo','p','yes','m','2026-12-24')")
        store.write_dump(self.db, self.dir / "history.sql")
        text = (self.dir / "history.sql").read_text("utf-8")
        self.db.close()
        (self.dir / "a.db").unlink()
        self.db = store.open_db(self.dir / "a.db", self.dir / "history.sql")
        self.assertEqual(store.dump_text(self.db), text)
        self.assertEqual(len(store.rows(self.db, "1")), 2)

    def test_newer_dump_wins_over_old_database(self):
        store.write_dump(self.db, self.dir / "history.sql")
        other = store.open_db(self.dir / "b.db", self.dir / "none.sql")
        store.save_run(other, "2026-12-23", "2026-12-23T11:00:00Z", "ok", None, {"lidl": 2})
        store.write_dump(other, self.dir / "history.sql")
        other.close()
        self.db.close()
        self.db = store.open_db(self.dir / "a.db", self.dir / "history.sql")
        self.assertEqual(store.last_success(self.db), "2026-12-23T11:00:00Z")

    def test_bad_dump(self):
        dump = self.dir / "bad.sql"
        for text in (store.SCHEMA + "ATTACH DATABASE 'x.db' AS x;", store.SCHEMA + "INSERT INTO offers VALUES(1);"):
            dump.write_text(text, "utf-8")
            with self.assertRaises(sqlite3.DatabaseError):
                store.open_db(self.dir / "c.db", dump)
            self.assertFalse((self.dir / "c.db").exists())

    def test_refused_run_does_not_hide_a_good_one(self):
        store.save_run(self.db, "2026-12-24", "2026-12-24T06:00:00Z", "ok", None, {"lidl": 9})
        store.save_run(self.db, "2026-12-24", "2026-12-24T18:00:00Z", guard.LOW, "x", {"lidl": 1})
        self.assertEqual(store.runs(self.db, "2026-12-25")[0]["status"], "ok")

    def test_atomic_write(self):
        path = self.dir / "f.txt"
        atomic_write_text(path, "old")
        with self.assertRaises(UnicodeEncodeError):
            atomic_write_text(path, "\ud800")
        self.assertEqual(path.read_text(), "old")
        self.assertEqual([p.name for p in self.dir.glob("*.tmp")], [])


class Guard(unittest.TestCase):
    USUAL = {"lidl": 100, "kaufland": 100, "billa": 100, "coop": 100, "fresh": 40}

    def days(self, *states):
        """Newest first: each is (status, factor)."""
        return [{"day": (TODAY - timedelta(n + 1)).isoformat(), "status": s, "total": int(440 * f),
                 **{k: int(v * f) for k, v in self.USUAL.items()}} for n, (s, f) in enumerate(states)]

    def low(self, counts, days, valid=None):
        return guard.low_problem(counts, days, self.USUAL if valid is None else valid, TODAY)[0]

    def test_first_run(self):
        self.assertIsNone(self.low(self.USUAL, []))
        self.assertIn("first run", self.low({**self.USUAL, "fresh": 0}, []))
        self.assertIn("first run", self.low({k: 6 for k in self.USUAL}, []))

    def test_low(self):
        good = self.days(("ok", 1), ("ok", 1))
        self.assertIsNone(self.low({**self.USUAL, "lidl": 55}, good))
        self.assertIn("lidl", self.low({**self.USUAL, "lidl": 45}, good))
        self.assertIn("total", self.low({k: v // 3 for k, v in self.USUAL.items()}, good))

    def test_leaflet_really_ended(self):
        good = self.days(("ok", 1), ("ok", 1))
        self.assertIsNone(self.low({**self.USUAL, "kaufland": 0}, good, {**self.USUAL, "kaufland": 0}))
        self.assertIn("only", self.low({}, good, {}))

    def test_third_low_day_is_accepted(self):
        now = {k: int(v * .4) for k, v in self.USUAL.items()}
        self.assertIsNotNone(self.low(now, self.days((guard.LOW, .4), ("ok", 1))))
        self.assertIsNone(self.low(now, self.days((guard.LOW, .4), (guard.LOW, .4), ("ok", 1))))
        self.assertIsNotNone(self.low(now, self.days((guard.FETCH, .4), (guard.LOW, .4), ("ok", 1))))
        self.assertIsNotNone(self.low(now, self.days((guard.LOW, .1), (guard.LOW, .4), ("ok", 1))))
        # the day after: the new level is a good day now, the median is still the old one
        self.assertIsNone(self.low(now, self.days(("ok", .4), (guard.LOW, .4), (guard.LOW, .4), *[("ok", 1)] * 5)))
        no_coop = {**self.USUAL, "coop": 0}
        self.assertIsNotNone(self.low(no_coop, self.days(("ok", 1), ("ok", 1), ("ok", 1))))
        self.assertIsNotNone(self.low({k: 1 for k in now}, self.days((guard.LOW, .01), (guard.LOW, .01), ("ok", 1))))

    def test_fetch(self):
        self.assertIsNone(guard.fetch_problem(100, 3, 10, None))
        self.assertIsNotNone(guard.fetch_problem(100, 0, 11, None))
        self.assertIsNotNone(guard.fetch_problem(100, 21, 0, None))
        self.assertIsNotNone(guard.fetch_problem(100, 0, 0, "HTTP 429"))


class Fetching(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.dir = Path(folder.name)
        self.calls, self.now, self.starts = [], 0.0, []

    def source(self, answers):
        def get(url):
            self.calls.append(url.rsplit("/", 1)[1])
            self.starts.append(self.now)
            answer = answers[len(self.calls) - 1]
            if isinstance(answer, Exception):
                raise answer
            return answer

        def sleep(seconds):
            self.now += seconds
        return KdeJeAkcia(self.dir, http_get=get, sleep=sleep, clock=lambda: self.now)

    @staticmethod
    def http(code):
        return urllib.error.HTTPError("https://kdejeakcia.sk/x", code, "", None, None)

    GOOD = (FIXTURES / "maslo.json").read_bytes()

    def test_spacing_404_and_replay(self):
        result = self.source([self.GOOD, self.http(404), self.http(503), self.GOOD]).fetch(["a", "b", "c"])
        self.assertEqual((result.ok, result.missing, result.failed), (["a", "c"], ["b"], {}))
        gaps = [b - a for a, b in zip(self.starts, self.starts[1:])]
        self.assertGreaterEqual(min(gaps), MIN_INTERVAL)
        self.assertGreaterEqual(MIN_INTERVAL, 1.2)
        replay = RawFolder(self.dir).fetch(["a", "b", "c", "d"])
        self.assertEqual((replay.ok, replay.missing, list(replay.failed)), (["a", "c"], ["b"], ["d"]))

    def test_block_stops_at_once(self):
        for answer in (self.http(403), self.http(429), self.http(302), Blocked("not JSON")):
            self.calls = []
            result = self.source([answer]).fetch(["a", "b"])
            self.assertTrue(result.stopped)
            self.assertEqual(self.calls, ["a"])

    def test_dead_site_stops(self):
        result = self.source([urllib.error.URLError("down")] * 99).fetch(list("abcdefgh"))
        self.assertIn("in a row", result.stopped)
        self.assertEqual(len(self.calls), 8)

    def test_large_or_endless_answer(self):
        class Drip:
            def read1(self, size):
                return b"x"
        with self.assertRaises(ValueError):
            read_answer(Drip(), 10, 60)
        with self.assertRaises(TimeoutError):
            read_answer(Drip(), 10**9, 0)

    def test_bad_answers(self):
        for body in (b"[]", b'{"success":false,"offers":[]}', b'{"success":true}', b"<html>"):
            with self.assertRaises(ValueError):
                parse("a", body)


class Saved(KdeJeAkcia):
    """Offers handed over directly."""
    def __init__(self, offers, stopped=None):
        self.offers, self.stopped = offers, stopped

    def fetch(self, slugs):
        return FetchResult(offers=self.offers, ok=slugs, stopped=self.stopped)


def many(per_shop=30):
    return [raw(f"Maslo druh{chr(97 + n % 26)}{n // 26}x", "250 g", round(1 + n / 100, 2), shop, end="2027-01-05")
            for shop in config.SHOPS for n in range(per_shop)]


class RunCase(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.dir = Path(folder.name)
        self.paths = pipeline.Paths(self.dir / "data", self.dir / "app" / "offers.json", self.dir / ".env")

    def go(self, offers, moment=NOON, **more):
        return pipeline.run(Saved(offers, more.pop("stopped", None)), moment, self.paths, FOODS, keys={}, **more)

    def app(self):
        return json.loads(self.paths.app_json.read_text("utf-8"))


class WholeRun(RunCase):
    def test_real_answers(self):
        names = [p.stem for p in FIXTURES.glob("*.json")]
        offers = RawFolder(FIXTURES).fetch(names).offers
        self.assertEqual(self.go(offers + many()), 0)
        data = self.app()
        self.assertEqual(export.validate(data), [])
        by_name = {(o["shop"], o["name"], o["price"]): o for o in data["offers"]}
        butter = by_name["billa", "Tradičné maslo 82 % Rajo", 1.59]
        self.assertEqual((butter["conditions"]["minPieces"], butter["unitPrice"]), (2, {"price": 6.36, "per": "kg"}))
        eggs = by_name["lidl", "Čerstvé vajcia „M“", 4.99]
        self.assertEqual((eggs["conditions"]["card"], eggs["size"], eggs["unitPrice"]),
                         (True, "30 ks", {"price": .17, "per": "ks"}))
        milk = next(o for o in data["offers"] if o["name"] == "Trvanlivé mlieko" and o["shop"] == "lidl")
        self.assertEqual((milk["foods"], milk["group"]), (["trvanlive-mlieko", "mlieko"], "mliecne-vajcia"))
        hidden = json.loads(self.paths.rejected.read_text("utf-8"))["rejected"]
        self.assertIn("Dámske podkolienky", [r["name"] for r in hidden])
        self.assertEqual(list(hidden[0]), ["shop", "name", "brand", "size", "price", "foods", "reason", "leafletUrl"])

    def test_same_shape_as_the_sample(self):
        self.go(many())
        sample = json.loads((config.ROOT / "contract" / "sample-offers.json").read_text("utf-8"))
        data = self.app()
        self.assertEqual(list(data), list(sample))
        self.assertEqual(data["shops"][0].keys(), sample["shops"][0].keys())
        self.assertEqual(data["groups"], sample["groups"])
        self.assertEqual([s["name"] for s in data["shops"]], [s["name"] for s in sample["shops"]])
        self.assertEqual([k for k in data["offers"][0] if k != "picture"],
                         [k for k in sample["offers"][0] if k != "picture"])      # older samples have no pictures
        self.assertEqual(export.validate(sample), [])

    def test_twice_is_the_same(self):
        self.go(many())
        dump, app = self.paths.dump.read_text("utf-8"), self.paths.app_json.read_text("utf-8")
        self.go(many())
        self.assertEqual((self.paths.dump.read_text("utf-8"), self.paths.app_json.read_text("utf-8")), (dump, app))

    def test_refused_keeps_everything(self):
        self.go(many())
        app, hidden = self.paths.app_json.read_text("utf-8"), self.paths.rejected.read_text("utf-8")
        later = NOON + timedelta(1)
        for offers, stopped in ((many(5), None), ([o for o in many() if o.shop != "coop"], None), (many(), "HTTP 403")):
            self.assertEqual(self.go(offers, later, stopped=stopped), 2)
            self.assertEqual(self.paths.app_json.read_text("utf-8"), app)
            self.assertEqual(self.paths.rejected.read_text("utf-8"), hidden)
        self.assertIn("refused", self.paths.dump.read_text("utf-8"))

    def test_three_low_days_across_fresh_machines(self):
        """In the cloud the database is rebuilt from the dump each day; the refused days must survive."""
        self.go(many())
        results = []
        for n in (1, 2, 3):
            self.paths.db.unlink()
            results.append(self.go(many(12), NOON + timedelta(n)))
        self.assertEqual(results, [2, 2, 0])
        self.assertEqual(len(self.app()["offers"]), 60)

    def test_three_runs_a_day(self):
        early = [raw(price=1.5, start="2026-12-01", end="2026-12-06")]
        self.go(many() + early, NOON - timedelta(20))
        apps, dumps = [], []
        for hour in (4, 10, 16):                                    # UTC; each on a fresh machine
            self.paths.db.unlink()
            self.assertEqual(self.go(many() + [raw()], NOON.replace(hour=hour, minute=23)), 0)
            apps.append(self.app())
            dumps.append(self.paths.dump.read_text("utf-8"))
        self.assertEqual([a.pop("lastUpdate")[11:16] for a in apps], ["04:23", "10:23", "16:23"])
        self.assertEqual(apps[0], apps[1])
        self.assertEqual(apps[0], apps[2])
        self.assertEqual(dumps[0].replace("T04:23", "T16:23"), dumps[2])
        past = {o["name"]: o["history"] for o in apps[2]["offers"]}
        self.assertEqual(past.pop("Maslo"), {"direction": "higher", "previousPrice": 1.5, "previousValidTo": "2026-12-06"})
        self.assertEqual(set(past.values()), {None})

    def test_days_count_not_runs(self):
        self.go(many())
        app = self.paths.app_json.read_text("utf-8")
        offers = [line for line in self.paths.dump.read_text("utf-8").splitlines() if "INTO offers" in line]
        codes = []
        for day in (1, 2, 3, 4):
            for hour in (4, 10, 16):
                self.paths.db.unlink()                              # only the committed text survives
                stopped = "HTTP 503" if (day, hour) == (1, 16) else None    # must not wipe out the low day
                codes.append(self.go(many(12), NOON.replace(hour=hour) + timedelta(day), stopped=stopped))
                if day < 3:
                    self.assertEqual(self.paths.app_json.read_text("utf-8"), app)
                    self.assertEqual([line for line in self.paths.dump.read_text("utf-8").splitlines()
                                      if "INTO offers" in line], offers)
        self.assertEqual(codes, [2] * 6 + [0] * 6)
        self.assertEqual(self.paths.dump.read_text("utf-8").count("INTO runs"), 5)

    def test_second_run_of_the_first_day_is_guarded(self):
        self.go(many(60))
        self.assertEqual(self.go(many(25), NOON + timedelta(hours=6)), 2)

    def test_crash_changes_nothing(self):
        self.go(many())
        app = self.paths.app_json.read_text("utf-8")
        good = export.validate
        self.addCleanup(setattr, export, "validate", good)
        export.validate = lambda data: ["broken"]
        with self.assertRaises(ValueError):
            self.go(many(25), NOON + timedelta(1))
        self.assertEqual(self.paths.app_json.read_text("utf-8"), app)

    def test_export_only(self):
        self.assertEqual(pipeline.export_only(NOON, self.paths, FOODS), 2)
        self.go(many())
        first = self.app()
        self.paths.db.unlink()
        self.paths.app_json.unlink()
        self.assertEqual(pipeline.export_only(NOON + timedelta(hours=1), self.paths, FOODS), 0)
        self.assertEqual(self.app(), first)
        pipeline.export_only(NOON + timedelta(days=13), self.paths, FOODS)
        self.assertEqual(self.app()["offers"], [])                  # all over

    def test_next_leaflet_same_price_is_shown_once(self):
        self.go(many() + [raw("Banány", "1 kg", 1.09, "coop", "banany"),
                          raw("Banány", "1 kg", 1.09, "coop", "banany", end="2027-01-04")])
        found = [o for o in self.app()["offers"] if o["name"] == "Banány"]
        self.assertEqual([o["validTo"] for o in found], ["2027-01-04"])


class SecondSourceTrouble(RunCase):
    """Whatever happens to the second source, the main offers are saved."""
    DETAILS = {"productType": "ac", "productName": "Rajo maslo", "unit": "g", "packageSize": 250.0}

    def record(self, key="k1", price=1.59, end="2026-12-27", **details):
        prices = [{"branchId": "1_31321828", "price": 2.49, "promoPrice": price, "unitPrice": price * 4,
                   "promoFrom": "2026-12-16", "promoTo": end}]
        return {"productKey": key, "companyId": "31321828", "reportDate": "2026-12-24T00:00:00.000+00:00",
                "productDetails": {**self.DETAILS, **details}, "prices": prices}

    def tesco(self):
        data = self.app()
        self.assertEqual(export.validate(data), [])
        self.assertEqual(len([o for o in data["offers"] if o["source"] == "kdejeakcia.sk"]), 150)
        return [o["price"] for o in data["offers"] if o["shop"] == "tesco"]

    def test_failure_keeps_old_offers_only_while_valid(self):
        def broken():
            raise OSError("no answer")
        self.assertEqual(self.go(many(), second=broken), 0)         # the first run ever, no old file
        self.assertEqual((self.tesco(), len(self.app()["sources"])), ([], 1))
        self.assertEqual(self.go(many(), second=lambda: [self.record()]), 0)
        self.assertEqual((self.tesco(), len(self.app()["sources"])), ([1.59], 2))
        for bad in (broken, lambda: [], lambda: None, lambda: {"a": 1}, lambda: ["x", None]):
            self.assertEqual(self.go(many(), NOON + timedelta(3), second=bad), 0)       # its last day
            self.assertEqual(self.tesco(), [1.59])
        pipeline.export_only(NOON + timedelta(3), self.paths, FOODS)
        self.assertEqual(self.tesco(), [1.59])
        self.assertEqual(self.go(many(), NOON + timedelta(4), second=broken), 0)
        self.assertEqual((self.tesco(), len(self.app()["sources"])), ([], 1))

    def test_offers_that_break_the_format(self):
        self.go(many(), second=lambda: [self.record()])
        good = pipeline.cenyslovensko.offers
        self.addCleanup(setattr, pipeline.cenyslovensko, "offers", good)
        for change in ({"price": -1}, {"price": float("nan")}, {"originalPrice": "x"}, {"brand": " "}, {"discountPct": 101},
                       {"conditions": None}, {"foods": ["unknown"]}):
            pipeline.cenyslovensko.offers = lambda *a, change=change: [{**o, **change} for o in good(*a)]
            self.assertEqual(self.go(many(), second=lambda: [self.record(price=1.39)]), 0, change)
            self.assertEqual(self.tesco(), [1.59], change)

    def test_same_offer_twice_and_damaged_old_file(self):
        twice = [self.record(), self.record(packageSize=500.0)]     # one id, two sizes
        self.assertEqual(self.go(many(), second=lambda: twice), 0)
        self.assertEqual(self.tesco(), [1.59])
        self.paths.app_json.write_text("{", "utf-8")
        self.assertEqual(self.go(many(), second=lambda: None), 0)
        self.assertEqual(self.tesco(), [])


class FakeAI:
    def __init__(self, gemini="yes", groq="yes"):
        self.answers, self.requests = {"googleapis": gemini, "groq": groq}, []

    def __call__(self, url, headers, body):
        name = "groq" if "groq" in url else "googleapis"
        self.requests.append((name, body))
        answer = self.answers[name]
        if isinstance(answer, Exception):
            raise answer
        prompt = body["contents"][0]["parts"][0]["text"] if name == "googleapis" else body["messages"][1]["content"]
        text = json.dumps({"answers": [{"item": i["item"], "answer": answer, "price": 0.01} for i in json.loads(prompt)]})
        if name == "googleapis":
            return {"candidates": [{"content": {"parts": [{"text": text}]}}]}
        return {"choices": [{"message": {"content": text}}]}


class ArtificialHelp(unittest.TestCase):
    KEYS = {"GEMINI_API_KEY": "test-one", "GROQ_API_KEY": "test-two"}

    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.dir = Path(folder.name)
        self.paths = pipeline.Paths(self.dir, self.dir / "offers.json", self.dir / ".env")

    def go(self, fake, keys=None, odd=None):
        offers = many() + (odd or [raw("Smotanový kúsok", "250 g (=1 kg 7,96)", 1.99, slug="maslo")])
        code = pipeline.run(Saved(offers), NOON, self.paths, FOODS, keys=self.KEYS if keys is None else keys, post=fake)
        self.assertEqual(code, 0)
        return {o["name"]: o for o in json.loads(self.paths.app_json.read_text("utf-8"))["offers"]}

    def test_yes_is_used_and_remembered(self):
        fake = FakeAI()
        offer = self.go(fake)["Smotanový kúsok"]
        self.assertEqual((offer["price"], offer["foods"]), (1.99, ["maslo"]))       # the price stays
        self.assertEqual([r[0] for r in fake.requests], ["googleapis"])
        self.assertNotIn("7,96", json.dumps(fake.requests, ensure_ascii=False))
        self.assertIn("Smotanový kúsok", self.go(fake))
        self.assertEqual(len(fake.requests), 1)
        self.assertIn("ai_answers VALUES", self.paths.dump.read_text("utf-8"))
        self.assertNotIn("test-one", self.paths.dump.read_text("utf-8"))

    def test_backup_and_failures(self):
        fake = FakeAI(gemini=TimeoutError())
        self.assertIn("Smotanový kúsok", self.go(fake))
        self.assertEqual([r[0] for r in fake.requests], ["googleapis", "groq"])

    def ask(self, *answers, questions=1, keys=None):
        """Asks with prepared answers. Returns (services asked, waiting times, stored answers, log)."""
        db = store.open_db(self.dir / "ask.db", self.dir / "none.sql")
        self.addCleanup(db.close)
        db.execute("DELETE FROM ai_answers")
        waits, asked, left = [], [], list(answers)

        def post(url, headers, body):
            asked.append("groq" if "groq" in url else "gemini")
            answer = left.pop(0)
            return FakeAI(answer, answer)(url, headers, body)
        helper = ai.Helper(db, keys or self.KEYS, "2026-12-24", FOODS, post, waits.append)
        for n in range(questions):
            helper(raw(f"Vec {n}"), "maslo")
        with self.assertLogs("collector", "WARNING") as logs:
            logging.getLogger("collector").warning("start")
            stored = helper.ask()
        db.rollback()
        self.assertNotIn("test-", " ".join(logs.output))
        return asked, waits, stored

    def test_busy_service_gets_one_more_chance(self):
        def error(code):
            return urllib.error.HTTPError("https://x.example/?key=test-one", code, "test-one", None, None)
        busy, wait = error(503), [ai.BUSY_WAIT]
        self.assertEqual(self.ask(busy, "yes"), (["gemini", "gemini"], wait, 1))
        self.assertEqual(self.ask(busy, busy, "yes"), (["gemini", "gemini", "groq"], wait, 1))
        self.assertEqual(self.ask(busy, busy, busy), (["gemini", "gemini", "groq"], wait, 0))   # never more than MAX_REQUESTS
        self.assertEqual(self.ask(error(429), "yes"), (["gemini", "groq"], [], 1))              # a limit is not "busy"
        self.assertEqual(self.ask("yes", "yes", busy, questions=60), (["gemini"] * 3, [], 40))  # no useless wait at the end

    def test_no_help(self):
        for fake in (FakeAI(TimeoutError(), OSError()), FakeAI("no"), FakeAI("DELETE", "9.99")):
            for name in ("offers.db", "history.sql"):
                (self.dir / name).unlink(missing_ok=True)
            self.assertNotIn("Smotanový kúsok", self.go(fake))
        fake = FakeAI()
        self.assertNotIn("Smotanový kúsok", self.go(fake, keys={}))
        self.assertEqual(fake.requests, [])

    def test_limits_and_hard_rules(self):
        fake = FakeAI()
        odd = [raw(f"Vec {chr(97 + n % 26)}{chr(97 + n // 26)}", "250 g", 2, slug="maslo") for n in range(200)]
        odd.append(raw("Pánske ponožky", "250 g", 2, slug="maslo"))
        self.assertNotIn("Pánske ponožky", self.go(fake, odd=odd))
        self.assertEqual(len(fake.requests), ai.MAX_REQUESTS)

    def test_keys(self):
        (self.dir / ".env").write_text("# x\nGEMINI_API_KEY='abc'\nOTHER=1\nGROQ_API_KEY=\n", "utf-8")
        self.assertEqual(ai.read_keys(self.dir / ".env", {}), {"GEMINI_API_KEY": "abc"})
        (self.dir / ".env").write_bytes(b"\xef\xbb\xbfGROQ_API_KEY=abc\r\n\xff\xfe")      # saved by Notepad, partly damaged
        self.assertEqual(ai.read_keys(self.dir / ".env", {}), {"GROQ_API_KEY": "abc"})
        self.assertEqual(ai.read_keys(self.dir / "none", {"GROQ_API_KEY": "z"}), {"GROQ_API_KEY": "z"})
        self.assertEqual(ai.read_keys(self.dir / "none", {"GEMINI_API_KEY": "", "GROQ_API_KEY": "  "}), {})

    def test_honest_name(self):
        from collector.sources.kdejeakcia import USER_AGENT
        self.assertIn("three times a day", USER_AGENT)


class Setup(unittest.TestCase):
    def test_foods(self):
        ids = [f.id for f in FOODS]
        self.assertEqual(len(ids), len(set(ids)))
        self.assertTrue(90 <= len(ids) <= 130)
        self.assertEqual({f.group for f in FOODS}, set(config.GROUPS))
        self.assertTrue(all(f.low < f.high for f in FOODS))

    def test_bratislava(self):
        def day(*parts):
            return bratislava_date(datetime(*parts, tzinfo=timezone.utc)).isoformat()
        self.assertEqual(day(2026, 12, 24, 22, 59), "2026-12-24")
        self.assertEqual(day(2026, 12, 24, 23, 0), "2026-12-25")
        self.assertEqual(day(2026, 7, 1, 22, 0), "2026-07-02")
        self.assertEqual(day(2026, 3, 28, 22, 30), "2026-03-28")
        self.assertEqual(day(2026, 3, 29, 22, 30), "2026-03-30")     # summer time began that morning
        self.assertEqual(day(2026, 10, 25, 22, 30), "2026-10-25")    # and ended


if __name__ == "__main__":
    unittest.main()
