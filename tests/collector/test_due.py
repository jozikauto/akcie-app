"""When the sources may be contacted, and the check of the AI keys. No internet."""
import json
import unittest
from datetime import datetime, timedelta, timezone

from tools import check_ai, due


def at(hour, minute=0, day=25):
    return datetime(2026, 12, day, hour, minute, tzinfo=timezone.utc)


class Due(unittest.TestCase):
    def test_once_for_every_start_time(self):
        self.assertTrue(due.is_due(at(10, 7), at(4, 10)))
        self.assertFalse(due.is_due(at(10, 37), at(10, 12)))
        self.assertFalse(due.is_due(at(15, 37), at(10, 12)))
        self.assertTrue(due.is_due(at(16, 7), at(10, 12)))

    def test_a_missed_start_is_made_up_later(self):
        self.assertTrue(due.is_due(at(9, 37), at(16, 10, day=24)))

    def test_night_belongs_to_the_evening_before(self):
        self.assertFalse(due.is_due(at(2), at(16, 10, day=24)))
        self.assertTrue(due.is_due(at(2), at(10, 10, day=24)))

    def test_three_hours_pause(self):
        self.assertFalse(due.is_due(at(16, 7), at(15, 40)))
        self.assertTrue(due.is_due(at(18, 40), at(15, 40)))

    def test_stops_after_two_failures(self):
        self.assertTrue(due.is_due(at(11), at(4, 10), [at(10, 7), at(4, 7)]))
        self.assertFalse(due.is_due(at(11), at(4, 10), [at(10, 7), at(10, 37)]))
        self.assertTrue(due.is_due(at(16, 7), at(4, 10), [at(10, 7), at(10, 37)]))

    def test_no_data_yet(self):
        self.assertTrue(due.is_due(at(5), None))

    def test_at_most_three_updates_a_day(self):
        now, last, count = at(0, 7, day=20), at(16, 7, day=19), 0
        while now < at(0, 0, day=25):
            if due.is_due(now, last):
                last, count = now, count + 1
            now += timedelta(minutes=30)
        self.assertEqual(count, 15)


class CheckAi(unittest.TestCase):
    KEYS = {"GEMINI_API_KEY": "secret-one", "GROQ_API_KEY": "secret-two"}

    @staticmethod
    def post(answer):
        text = json.dumps({"answers": [{"item": 0, "answer": answer}]})
        return lambda *args: {"candidates": [{"content": {"parts": [{"text": text}]}}],
                              "choices": [{"message": {"content": text}}]}

    def test_works(self):
        self.assertTrue(all(good for _, good, _ in check_ai.check(self.KEYS, self.post("yes"))))
        self.assertFalse(any(good for _, good, _ in check_ai.check(self.KEYS, self.post("no"))))

    def test_missing_key(self):
        self.assertEqual([good for _, good, _ in check_ai.check({}, self.post("yes"))], [False, False])

    def test_error_never_shows_the_key(self):
        def broken(url, headers, body):
            raise OSError(str(headers))
        self.assertNotIn("secret", str(check_ai.check(self.KEYS, broken)))


if __name__ == "__main__":
    unittest.main()
