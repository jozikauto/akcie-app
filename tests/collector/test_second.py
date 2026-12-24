"""The second source, cenyslovensko.sk. Invented records, no network."""
import json
import unittest
from datetime import date

from collector.sources import cenyslovensko as second

TODAY = date(2026, 12, 24)
GROUPS = {"maslo": "mliecne-vajcia", "olej": "trvanlive"}
BILLA, TESCO, TERNO = "31347037", "31321828", "50020188"


def row(branch, company=BILLA, **change):
    return {"branchId": f"{branch}_{company}", "price": 2.49, "promoPrice": 1.59, "unitPrice": 6.36,
            "promoFrom": "2026-12-16", "promoTo": "2026-12-27", **change}


def record(prices, name="Rajo maslo", **change):
    details = {"productType": "ac", "productName": name, "unit": "g", "packageSize": 250.0}
    return {"productKey": "k1", "companyId": BILLA, "reportDate": "2026-12-24T00:00:00.000+00:00",
            "productDetails": {**details, **change}, "prices": prices}


def offers(*records):
    return second.offers(list(records), TODAY, GROUPS)


class Second(unittest.TestCase):
    def test_offer(self):
        (o,) = offers(record([row(1), row(2)]))
        self.assertEqual((o["shop"], o["name"], o["size"], o["price"], o["originalPrice"], o["discountPct"]),
                         ("billa", "Rajo maslo", "250 g", 1.59, 2.49, 36))
        self.assertEqual((o["unitPrice"], o["validTo"], o["someStores"]), ({"price": 6.36, "per": "kg"}, "2026-12-27", False))

    def test_shop_comes_from_the_branch(self):
        """One record holds several chains. A Tesco price must never be shown as a Billa price."""
        result = offers(record([row(1), row(1, TESCO, promoPrice=1.69, unitPrice=6.76), row(1, TERNO, promoPrice=.99)]))
        self.assertEqual({o["shop"]: o["price"] for o in result}, {"billa": 1.59, "tesco": 1.69})

    def test_most_common_price_and_some_stores(self):
        many = record([row(n) for n in range(10)])
        few = record([row(n, promoPrice=1.19, unitPrice=4.76) for n in range(3)], name="Iné maslo")
        few["productKey"] = "k2"
        mixed = record([row(1), row(2), row(3, promoPrice=1.09)])
        self.assertEqual({o["price"]: o["someStores"] for o in offers(many, few)}, {1.59: False, 1.19: True})
        self.assertEqual([o["price"] for o in offers(mixed)], [1.59])

    def test_not_an_offer(self):
        for change in ({"promoPrice": 2.49}, {"promoPrice": None}, {"promoTo": "2026-12-23"}, {"promoFrom": "2026-12-25"},
                       {"price": "x"}, {"promoPrice": float("nan")}, {"promoFrom": "2020-01-01"}, {"promoPrice": .1}):
            self.assertEqual(offers(record([row(1, **change)])), [], change)
        old = record([row(1)])
        old["reportDate"] = "2026-12-20"
        self.assertEqual(offers(old, record([row(1)], productType="cd"), {}, record(None), record([None, {}])), [])

    def test_doubtful_unit_price_is_left_out(self):
        (o,) = offers(record([row(1, unitPrice=9.99)]))
        self.assertIsNone(o["unitPrice"])
        self.assertIsNone(o["unitPriceSource"])

    def test_names(self):
        self.assertEqual(second._name("MASLO TRADIČNÉ", "Maslo"), ("Maslo tradičné", None))
        self.assertEqual(second._name("RAJO MASLO 250G", "Maslo", 250.0, "g"), ("Rajo maslo", None))
        self.assertEqual(second._name("TS REP.OLEJ 1l", "Repkový olej", 1.0, "l"), ("Repkový olej", None))
        self.assertEqual(second._name("Slovenska farma maslo 82%", "Maslo"), ("Slovenska farma maslo 82 %", None))
        # a short form nobody can be sure about: the plain food name, and the shop's words next to it
        self.assertEqual(second._name("SEDITA CUKR.XYZ.", "Kryštálový cukor"), ("Kryštálový cukor", "Sedita cukr. xyz"))
        self.assertEqual(second._name(None, "Maslo"), ("Maslo", None))

    def test_ordinary_price_called_promo(self):
        """Tesco: most branches have the "promo" price as their ordinary one, a few still report the older, dearer one."""
        usual = [row(n, price=1.59) for n in range(3)]
        self.assertEqual(offers(record([*usual, row(8), row(9)])), [])
        self.assertEqual(len(offers(record([*usual[:1], row(8), row(9)]))), 1)

    def test_handful_of_branches_is_left_out(self):
        many = record([row(n) for n in range(100)])
        for count, shown in ((4, 1), (5, 2)):
            few = {**record([row(n, promoPrice=.99, unitPrice=3.96) for n in range(count)]), "productKey": "k2"}
            self.assertEqual(len(offers(many, few)), shown)

    def test_same_unit_price_in_another_size(self):
        (extra,) = offers(record([row(1)], name="Rajo maslo tradičné"))
        main = {"shop": "billa", "foods": ["maslo"], "name": "Rajo maslo", "price": .64, "validFrom": "2026-12-20",
                "validTo": "2026-12-31", "unitPrice": {"price": 6.36, "per": "kg"}}
        self.assertEqual(second.only_new([extra], [main]), [])
        for change in ({"name": "Tami maslo"}, {"unitPrice": None}, {"unitPrice": {"price": 6.4, "per": "kg"}}):
            self.assertEqual(second.only_new([extra], [{**main, **change}]), [extra])

    def test_main_source_wins(self):
        extra = offers(record([row(1)]))
        main = {"shop": "billa", "foods": ["maslo"], "price": 1.59, "validFrom": "2026-12-20", "validTo": "2026-12-31"}
        self.assertEqual(second.only_new(extra, [main]), [])
        for change in ({"shop": "lidl"}, {"price": 1.49}, {"foods": ["olej"]}, {"validTo": "2026-12-15"}):
            self.assertEqual(second.only_new(extra, [{**main, **change}]), extra)

    def test_fetch(self):
        pages = [{"count": 3, "content": [1, 2]}, {"count": 3, "content": [3]}]
        waits = []
        got = second.fetch(lambda url: json.dumps(pages[len(waits)]).encode(), waits.append)
        self.assertEqual((got, len(waits)), ([1, 2, 3], 1))
        self.assertGreaterEqual(waits[0], 1)
        for bad in ({"count": 9, "content": []}, {"content": [1]}, {"count": 1, "content": {}}):
            with self.assertRaises(ValueError):
                second.fetch(lambda url, bad=bad: json.dumps(bad).encode(), lambda s: None)


if __name__ == "__main__":
    unittest.main()
