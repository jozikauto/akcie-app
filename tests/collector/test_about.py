"""The words about the kind: kept for the filters, without prices, sizes and conditions."""
import unittest

from collector.rules import about


class About(unittest.TestCase):
    def test_kind_stays_and_prices_go(self):
        self.assertEqual(about("plnotučné 3,5 % · 1 l · Cena s kupónom v aplikácii Clubcard"), "plnotučné 3,5 %")
        self.assertEqual(about("Tradičná kvalita · plnotučné 3,6% 1 l"), "plnotučné 3,6%")
        self.assertEqual(about("14% 250 g · 1 kg = 3,56 €"), "14%")
        self.assertEqual(about("mäkký, hrudkovitý"), "mäkký, hrudkovitý")

    def test_nothing_useful_is_none(self):
        for text in ("", "1 l", "cena za 1 kg", "rôzne druhy · 145 g (=1 kg 2,21)", "+ záloh za obal 0,15 €",
                     "Bravčové mäso pochádza z EÚ", "zľava 33 %"):
            self.assertIsNone(about(text), text)

    def test_other_products_of_the_leaflet_do_not_count(self):
        self.assertEqual(about("bez kosti · V akciovej ponuke aj plece s kosťou, 1 kg za 3 €"), "bez kosti")


if __name__ == "__main__":
    unittest.main()
