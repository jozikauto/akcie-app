"""Rules of foods.toml found by reading real offers, and the Tesco Clubcard and coupon prices."""
import unittest

from collector import config
from collector.parse_text import read
from collector.rules import find_foods

FOODS = config.load_foods()


def foods(name, description=""):
    return find_foods(name, None, description, FOODS)[0]


class Foods(unittest.TestCase):
    def test_refused(self):
        for food, *names in (
                ("pasteta", "Francúzska nátierka", "Nika oštiepková nátierka", "Lososová nátierka", "Bánovecká nátierka"),
                ("kolace", "Perníkové medvedíky"),
                ("cokolada", "K Classic, Čokoládové tyčinky", "J. D. GROSS Mint Chocolate"),
                ("salat", "Rybací šalát exklusiv pikantný", "Šalát chalupársky"),
                ("chlieb", "Bezgluténová zmes na svetlý chlieb a pečivo"),
                ("zemiaky", "Zemiaky sladké"), ("mak", "Tyčinka višňa - mak"), ("med", "Anticol Med & Citrón"),
                ("mrkva", "Zmes mrkva s hráškom"), ("slanina", "Tuc originál, syr, slanina"),
                ("syr", "Tuc originál, syr, slanina"), ("kakao", "Váš závin kakao-malina, škorica-pomaranč"),
                ("cesnak", "Smotanový tavený syr Natural, Cesnak kôpor, s korením"), ("parenica", "Oštiepok parenicový"),
                ("instantna-kava", "Instantná káva Nescafé 3 v 1"), ("ryza", "Ryža slovenská bezvaječná")):
            for name in names:
                self.assertNotIn(food, foods(name), name)

    def test_kept(self):
        for food, *names in (
                ("pasteta", "Hamé mäsová nátierka", "Bravčová paštéta", "Májka"), ("cokolada", "Milka čokoláda"),
                ("salat", "Ľadový šalát"), ("zemiaky", "Zemiaky konzumné neskoré"), ("mak", "Mak modrý", "Mak mletý 100%"),
                ("med", "Med kvetový"), ("mrkva", "Mrkva"), ("cesnak", "Cesnak"), ("ryza", "Ryža guľatozrnná"),
                ("cestoviny", "Ryža slovenská bezvaječná"), ("zemiakovy-salat", "Šalát zemiakový"),
                ("zakysane-mlieko", "Acidofilné mlieko"), ("syr", "Oštiepok parenicový"), ("parenica", "Parenica údená"),
                ("instantna-kava", "Instantná káva Nescafé Gold"), ("kava", "Instantná káva Nescafé 3 v 1")):
            for name in names:
                self.assertIn(food, foods(name), name)


class Tesco(unittest.TestCase):
    def check(self, expected, description, price, unit="", source=None):
        r = read("Tovar", description, unit, price, source, "kg" if source else None)
        self.assertEqual((r.card, r.coupon, r.problem, r.unit_price), expected, description)

    def test_clubcard(self):
        text = "200 g · Bežná cena: 1,79 (1 kg = 8,95) S Clubcard: 1 kg = 4,95"
        self.check((True, False, None, 4.95), text, .99)
        self.check((False, False, None, 8.95), text, 1.79)

    def test_coupon(self):
        text = "250 g, (1 kg = 3,56) S kupónom: 1 kg = 3,16"
        self.check((False, True, None, 3.16), text, .79)
        self.check((False, False, None, 3.56), text, .89)
        three = "1000 g · Bežná cena: 19,99 (1 kg = 19,99) · S Clubcard: 1 kg = 11,59 · S kupónom: 1 kg = 10,99"
        self.check((True, False, None, 11.59), three, 11.59)
        self.check((False, True, None, 10.99), three, 10.99)
        self.check((False, True, None, .79), "1 l · Cena s kupónom v aplikácii Clubcard", .79)

    def test_price_above_the_coupon_price_needs_no_coupon(self):
        text = "voľný predaj, 1 kg · S kupónom: 1 kg = 0,99"
        self.check((False, False, None, 1.19), text, 1.19)
        self.check((False, True, None, .99), text, .99)
        for price in (.89, 2.49):                           # cheaper than the coupon, or far from it: not clear
            self.assertEqual(read("Tovar", text, "1 kg", price, None, None).problem, "unclear-condition")


if __name__ == "__main__":
    unittest.main()
