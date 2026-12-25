"""Asks each AI service one tiny question, to see that the keys work. Never prints a key or an answer.

    python -m tools.check_ai

In GitHub Actions the result is shown on the page of the run.
"""
from __future__ import annotations

import json
import os
import sys

from collector import ai, config

SERVICES = (("Gemini", "GEMINI_API_KEY", ai.ask_gemini), ("Groq", "GROQ_API_KEY", ai.ask_groq))
QUESTION = json.dumps([{"item": 0, "food": "Maslo", "product": "Čerstvé maslo 82 % | 250 g"}], ensure_ascii=False)


def check(keys: dict, post=ai._post) -> list:
    """(service, works, text) for every service."""
    result = []
    for name, key_name, ask in SERVICES:
        if not keys.get(key_name):
            result.append((name, False, "there is no key"))
            continue
        try:
            good = ai.Helper._read(ask(keys[key_name], QUESTION, post), 1).get(0) == "yes"
            result.append((name, good, "the key works" if good else "the answer was wrong"))
        except Exception as error:      # never the error text, only its kind
            result.append((name, False, f"no answer: {type(error).__name__} {getattr(error, 'code', '')}".strip()))
    return result


def main() -> int:
    result = check(ai.read_keys(config.ROOT / ".env"))
    for name, good, text in result:
        mark = f"::{'notice' if good else 'error'}::" if os.environ.get("GITHUB_ACTIONS") else ""
        print(f"{mark}{name}: {text}")
    return 0 if all(good for _, good, _ in result) else 1


if __name__ == "__main__":
    sys.exit(main())
