"""Tests of the offer pictures. No network: pages are small generated images."""
import io
import json
import re
import tempfile
import unittest
import urllib.error
from pathlib import Path
from unittest import mock

from collector import config, export, pictures, pipeline
from collector.pages import IMAGE_URL, MIN_INTERVAL, Pages, Spot, page_addresses, read_link
from collector.sources.kdejeakcia import USER_AGENT, Blocked
from tests.collector.test_collector import FOODS, NOON, Saved, many, raw

LEAFLET = "https://kdejeakcia.sk/letaky/lidl-letak__123-abc"
STORE = "https://storage.googleapis.com/letaky-19d85.firebasestorage.app/"
needs_pillow = unittest.skipUnless(pictures.READY, "Pillow is not installed")


def leaflet_html(folder="lidl-1/55-letak", numbers=(1, 2, 3), other="billa-1/66-letak"):
    """Like the real page: escaped JSON, and covers of other leaflets."""
    pages = "".join(f',{{\\"pageNumber\\":{n},\\"imageUrl\\":\\"{STORE}{folder}/page-{n}.webp\\"}}' for n in numbers)
    return (f'<meta property="og:image" content="{STORE}{folder}/page-1.webp"/>'
            f'<img src="/_next/image?url={STORE}{other}/page-2.webp&amp;w=16">'
            f'<script>[{{\\"pageNumber\\":2,\\"imageUrl\\":\\"{STORE}{other}/page-2.webp\\"}}{pages}]</script>').encode()


def page_image(kind="WEBP", size=(600, 800)):
    """Red page with a price tag in every part, and one colourful product at 60..200 x 80..200."""
    from PIL import Image, ImageDraw
    image = Image.new("RGB", size, (200, 20, 20))
    draw = ImageDraw.Draw(image)
    for x in range(0, size[0], 100):
        for y in range(0, size[1], 100):
            draw.rectangle((x + 5, y + 60, x + 45, y + 80), fill=(255, 240, 0))
    for x in range(60, min(200, size[0])):
        for y in range(80, min(200, size[1])):
            image.putpixel((x, y), (40 + x % 90, 90 + y % 100, 200 - (x + y) % 80))
    out = io.BytesIO()
    image.save(out, kind, quality=90)
    return out.getvalue()


def offers(*links):
    return {"offers": [{"id": f"id{n}", "shop": "lidl", "leafletUrl": link} for n, link in enumerate(links)]}


class Web:
    """A fake internet that remembers the requests."""
    def __init__(self, answers):
        self.answers, self.asked, self.now = answers, [], 0.0

    def get(self, url, limit, seconds):
        self.asked.append((url, self.now))
        answer = self.answers.get(url)
        if answer is None:
            raise urllib.error.HTTPError(url, 404, "no", {}, None)
        if isinstance(answer, int):
            raise urllib.error.HTTPError(url, answer, "no", {}, None)
        if isinstance(answer, Exception):
            raise answer
        return answer

    def sleep(self, seconds):
        self.now += seconds

    def pages(self, cache, seconds=900, **more):
        return Pages(cache, seconds, http_get=self.get, sleep=self.sleep, clock=lambda: self.now, **more)

    def urls(self):
        return [u for u, _ in self.asked]


class Folder(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.dir = Path(folder.name)
        self.out, self.cache = self.dir / "pictures", self.dir / "pages"

    def files(self):
        return sorted(p.name for p in self.out.glob("*")) if self.out.exists() else []


class Positions(unittest.TestCase):
    def test_good(self):
        self.assertEqual(read_link(LEAFLET + "#strana-26~49.8,19,50.2,30.6"), Spot(LEAFLET, 26, (49.8, 19, 50.2, 30.6)))
        self.assertEqual(read_link(LEAFLET + "#strana-1~60,4,40.4,59").box, (60, 4, 40, 59))      # rounding

    def test_bad(self):
        for link in (None, 5, "", LEAFLET, LEAFLET + "#strana-1", LEAFLET + "#strana-1~1,2,3",
                     LEAFLET + "#strana-1~10,10,95,20", LEAFLET + "#strana-1~10,10,1,20", LEAFLET + "#strana-1~100,1,5,5",
                     LEAFLET + "#strana-1~-1,2,30,30", LEAFLET + "#strana-1~nan,2,30,30",
                     "http://kdejeakcia.sk/letaky/a#strana-1~1,2,30,30", "https://kdejeakcia.sk.evil.sk/letaky/a#strana-1~1,2,30,30",
                     "https://kdejeakcia.sk/letaky/../api#strana-1~1,2,30,30", LEAFLET + "#strana-1~1,2,30,30\n"):
            self.assertIsNone(read_link(link), link)


class Addresses(unittest.TestCase):
    def test_only_this_leaflet(self):
        found = page_addresses(leaflet_html().decode())
        self.assertEqual(found, {n: f"{STORE}lidl-1/55-letak/page-{n}.webp" for n in (1, 2, 3)})

    def test_without_main_image(self):
        text = leaflet_html().decode()
        self.assertEqual(set(page_addresses(text[text.index("<img"):])), {1, 2, 3})
        mixed = leaflet_html(numbers=(1,)).decode()
        self.assertEqual(page_addresses(mixed[mixed.index("<img"):]), {})        # not clear which one

    def test_other_hosts_refused(self):
        self.assertEqual(page_addresses(leaflet_html().decode().replace("storage.googleapis.com", "evil.example")), {})
        for bad in ("https://storage.googleapis.com/other-bucket/a/page-1.webp", STORE + "a/../b/page-1.webp",
                    STORE + "a/page-1.svg", STORE + "a/page-1.webp?x=1", "http" + STORE[5:] + "a/page-1.webp"):
            self.assertIsNone(IMAGE_URL.fullmatch(bad), bad)


class Names(unittest.TestCase):
    def test_names(self):
        spot = read_link(LEAFLET + "#strana-1~1,2,30,30")
        name = pictures.base_name("b00e70099c299c", spot)
        self.assertEqual(name, pictures.base_name("b00e70099c299c", spot))
        self.assertTrue(name.startswith("b00e70099c299c-"))
        self.assertNotEqual(name, pictures.base_name("b00e70099c299c", read_link(LEAFLET + "#strana-1~1,2,30,31")))
        for strange in ("../../x", "CON", "a b", "ž", "x" * 300):
            self.assertRegex(pictures.base_name(strange, spot) + ".webp", pictures.OWN_FILE)


class Downloads(Folder):
    def test_polite_and_never_twice(self):
        image = b"RIFF\0\0\0\0WEBPxxxx"
        web = Web({LEAFLET: leaflet_html(), **{f"{STORE}lidl-1/55-letak/page-{n}.webp": image for n in (1, 2, 3)}})
        pages = web.pages(self.cache)
        for n in (1, 2, 3, 1):
            self.assertEqual(pages.image(LEAFLET, n), image)
        times = [t for _, t in web.asked]
        self.assertEqual(len(times), 4)
        self.assertTrue(all(b - a >= max(1.2, MIN_INTERVAL) - 1e-9 for a, b in zip(times, times[1:])))
        again = web.pages(self.cache, offline=True)
        self.assertEqual(again.image(LEAFLET, 2), image)
        self.assertEqual((len(web.asked), again.downloads), (4, 0))
        self.assertIn("non-commercial", USER_AGENT)

    def test_stops(self):
        for answer in (401, 403, 429, 302, b"<title>Just a moment...</title>"):
            web = Web({LEAFLET: answer})
            pages = web.pages(self.cache)
            for _ in range(3):
                with self.assertRaises(Exception):
                    pages.image(LEAFLET, 1)
            with self.assertRaises(Blocked):
                pages.image(LEAFLET + "2", 1)
            self.assertEqual(len(web.asked), 1, answer)
            self.assertTrue(pages.stopped)

    def test_bad_answers_are_not_kept(self):
        web = Web({LEAFLET: leaflet_html(), f"{STORE}lidl-1/55-letak/page-1.webp": b"<html>sorry</html>"})
        pages = web.pages(self.cache)
        with self.assertRaises(ValueError):
            pages.image(LEAFLET, 1)
        self.assertEqual(len(list(self.cache.glob("*"))), 1)            # only the leaflet
        for n in range(2, 9):
            with self.assertRaises(Exception):
                web.pages(self.cache).image(f"{LEAFLET}{n}", 1)

    def test_many_failures_and_time_limit(self):
        web = Web({})
        pages = web.pages(self.cache)
        for n in range(9):
            with self.assertRaises(Exception):
                pages.image(f"{LEAFLET}{n}", 1)
        self.assertEqual(len(web.asked), 4)
        late = web.pages(self.cache, seconds=1)
        with self.assertRaises(Exception):
            late.image(LEAFLET, 1)
        self.assertEqual((late.downloads, late.stopped), (0, "time limit"))


@needs_pillow
class Making(Folder):
    BOX = "#strana-1~5,5,40,30"

    def web(self, **more):
        return Web({LEAFLET: leaflet_html(), f"{STORE}lidl-1/55-letak/page-1.webp": page_image(),
                    f"{STORE}lidl-1/55-letak/page-2.webp": page_image("PNG"), **more})

    def test_makes_reuses_and_cleans(self):
        web = self.web()
        data = offers(LEAFLET + self.BOX, LEAFLET + "#strana-1~50,50,40,30", LEAFLET + "#strana-2~5,5,40,30", None)
        pictures.fill(data, self.out, web.pages(self.cache))
        found = [o["picture"] for o in data["offers"]]
        self.assertTrue(all(found[:3]))
        self.assertIsNone(found[3])
        self.assertTrue(all(export.good_picture(p) for p in found))
        self.assertEqual((found[0]["w"], found[0]["h"]), (240, 240))
        self.assertEqual(len(web.asked), 3)
        self.assertEqual(len(self.files()), 6)
        from PIL import Image
        with Image.open(self.out / Path(found[0]["thumb"]).name) as thumb:
            self.assertEqual((thumb.format, thumb.size), ("WEBP", (240, 240)))
        # Same offers on another PC without the page cache: nothing is downloaded.
        pictures.fill(data, self.out, web.pages(self.dir / "empty"))
        self.assertEqual(([o["picture"] for o in data["offers"]], len(web.asked)), (found, 3))
        # One offer moved: only its page is needed, and the old files go away.
        data["offers"][0]["leafletUrl"] = LEAFLET + "#strana-1~5,5,41,30"
        pictures.fill(data, self.out, web.pages(self.cache, offline=True))
        self.assertNotEqual(data["offers"][0]["picture"]["full"], found[0]["full"])
        (self.out / "notes.webp").write_bytes(b"x")
        pictures.clean(data, self.out)
        self.assertEqual(len(self.files()), 7)
        self.assertIn("notes.webp", self.files())
        self.assertNotIn(Path(found[0]["full"]).name, self.files())

    def test_product_is_found(self):
        from collector import cutout
        page = pictures.open_page(page_image())
        rect = cutout.find_product(page, (20, 40, 290, 290), cutout.common_colours(page))
        for value, wanted in zip(rect, (60, 80, 200, 200)):
            self.assertAlmostEqual(value, wanted, delta=14)
        cut = cutout.find_product(page, (20, 40, 165, 290), cutout.common_colours(page))      # box cuts the product
        self.assertAlmostEqual(cut[2], 200, delta=14)
        self.assertIsNone(cutout.find_product(page, (300, 400, 560, 700), cutout.common_colours(page)))

    def test_small_files(self):
        from PIL import Image
        noise = Image.effect_noise((720, 720), 90).convert("RGB")
        self.assertLessEqual(len(pictures._webp(noise, pictures.FULL_BYTES)), pictures.FULL_BYTES)

    def test_bad_images(self):
        with self.assertRaises(ValueError):
            pictures.open_page(page_image(size=(100, 100)))
        with mock.patch.object(pictures, "MAX_PIXELS", 1000), self.assertRaises(ValueError):
            pictures.open_page(page_image())
        for body in (page_image()[:3000], b"RIFF\0\0\0\0WEBPxxxx", b"GIF89a" + b"\0" * 50):
            web = self.web(**{f"{STORE}lidl-1/55-letak/page-1.webp": body})
            data = offers(LEAFLET + self.BOX, LEAFLET + "#strana-2~5,5,40,30")
            pictures.fill(data, self.out, web.pages(self.dir / str(len(body))))
            self.assertIsNone(data["offers"][0]["picture"])
            self.assertIsNotNone(data["offers"][1]["picture"])          # the others still get one

    def test_damaged_file_is_made_again(self):
        data = offers(LEAFLET + self.BOX)
        web = self.web()
        pictures.fill(data, self.out, web.pages(self.cache))
        path = self.out / Path(data["offers"][0]["picture"]["full"]).name
        good = path.read_bytes()
        path.write_bytes(good[:200])
        pictures.fill(data, self.out, web.pages(self.cache, offline=True))
        self.assertEqual(path.read_bytes(), good)

    def test_without_pillow_old_pictures_stay(self):
        data = offers(LEAFLET + self.BOX, LEAFLET + "#strana-2~5,5,40,30")
        web = self.web()
        pictures.fill({"offers": data["offers"][:1]}, self.out, web.pages(self.cache))
        before = data["offers"][0]["picture"]
        with mock.patch.object(pictures, "READY", False):
            pictures.fill(data, self.out, web.pages(self.dir / "empty"))
        self.assertEqual([o["picture"] for o in data["offers"]], [before, None])


class NeverInTheWay(Folder):
    """Prices are saved whatever happens to the pictures."""
    def setUp(self):
        super().setUp()
        self.paths = pipeline.Paths(self.dir / "data", self.dir / "app" / "offers.json", self.dir / ".env")
        self.offers = many() + [raw("Maslo Tatra", leaflet_url=LEAFLET + "#strana-1~5,5,40,30")]

    def go(self, pages):
        code = pipeline.run(Saved(self.offers), NOON, self.paths, FOODS, keys={}, pages=pages)
        data = json.loads(self.paths.app_json.read_text("utf-8"))
        self.assertEqual((code, export.validate(data)), (0, []))
        return next(o for o in data["offers"] if o["name"] == "Maslo Tatra")["picture"]

    def test_failures(self):
        self.assertIsNone(self.go(None))
        for answer in (403, 500, OSError("no network"), b"", RuntimeError("bug")):
            self.assertIsNone(self.go(Web({LEAFLET: answer}).pages(self.cache)))
        with mock.patch.object(pictures, "_fill", side_effect=RuntimeError("bug")):
            self.assertIsNone(self.go(None))
        with mock.patch.object(pictures, "READY", False):
            web = Web({LEAFLET: leaflet_html()})
            self.assertIsNone(self.go(web.pages(self.cache)))
            self.assertEqual(web.asked, [])

    @needs_pillow
    def test_run_and_pictures_command(self):
        web = Web({LEAFLET: leaflet_html(), f"{STORE}lidl-1/55-letak/page-1.webp": page_image()})
        self.assertIsNone(self.go(None))
        before = json.loads(self.paths.app_json.read_text("utf-8"))
        self.assertEqual(pipeline.pictures_only(self.paths, web.pages(self.cache), "2026-12-24"), 0)
        after = json.loads(self.paths.app_json.read_text("utf-8"))
        self.assertEqual(sum(o["picture"] is not None for o in after["offers"]), 1)
        for o in before["offers"] + after["offers"]:
            o.pop("picture")
        self.assertEqual(before, after)
        self.assertIsNotNone(self.go(None))                             # reused by a normal run
        self.assertEqual(pipeline.export_only(NOON, self.paths, FOODS), 0)
        self.assertIn('"full":"data/pictures/', self.paths.app_json.read_text("utf-8"))

    def test_pictures_command_needs_real_offers(self):
        self.assertEqual(pipeline.pictures_only(self.paths, None, "2026-12-24"), 2)
        sample = (config.ROOT / "contract" / "sample-offers.json").read_text("utf-8")
        self.paths.app_json.parent.mkdir(parents=True)
        self.paths.app_json.write_text(sample, "utf-8")
        self.assertEqual(pipeline.pictures_only(self.paths, None, "2026-12-24"), 2)
        self.assertEqual(self.paths.app_json.read_text("utf-8"), sample)


class Format(unittest.TestCase):
    def test_picture_field(self):
        good = {"full": "data/pictures/a-1.webp", "thumb": "data/pictures/a-1-t.webp", "w": 300, "h": 200}
        self.assertTrue(export.good_picture(good) and export.good_picture(None))
        for change in ({"full": "data/pictures/../x.webp"}, {"full": "https://x.sk/a-1.webp"}, {"thumb": "data/pictures/b-t.webp"},
                       {"w": 0}, {"h": 721}, {"w": True}, {"full": None}):
            self.assertFalse(export.good_picture({**good, **change}), change)

    def test_requirements_are_pinned(self):
        lines = (config.ROOT / "collector" / "requirements.txt").read_text("utf-8").split()
        self.assertTrue(lines and all(re.fullmatch(r"[a-z0-9-]+==[\d.]+", line) for line in lines))


if __name__ == "__main__":
    unittest.main()
