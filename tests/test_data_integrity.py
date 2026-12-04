"""Offline integrity tests for the tokenizer long-tail data files.

Uses only the standard library. Exercises selection logic with a stub encoder so
no tiktoken encoding is downloaded and no model/network call is made.
"""

from __future__ import annotations

import json
import sys
import unicodedata
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))


def load(name: str):
    return json.loads((ROOT / name).read_text(encoding="utf-8"))


class DataIntegrityTest(unittest.TestCase):
    def test_tokens_json_shape(self) -> None:
        d = load("tokens.json")
        self.assertEqual(d["encoding"], "o200k_base")
        self.assertEqual(len(d["longtail"]), 100)
        self.assertEqual(len(d["controls"]), 20)
        self.assertGreaterEqual(d["eligible_count"], len(d["longtail"]))
        self.assertEqual([r["rank"] for r in d["longtail"]],
                         sorted((r["rank"] for r in d["longtail"]), reverse=True))

    def test_every_token_entry_is_self_consistent(self) -> None:
        d = load("tokens.json")
        for group in ("longtail", "controls"):
            for e in d[group]:
                with self.subTest(token_id=e["token_id"], group=group):
                    self.assertEqual(e["byte_len"], len(e["text"].encode("utf-8")))
                    self.assertEqual(e["repr"], repr(e["text"]))
                    self.assertEqual(e["n_codepoints"], len(e["text"]))
                    self.assertEqual(
                        e["codepoints"], [f"U+{ord(c):04X}" for c in e["text"]]
                    )
                    self.assertTrue(e["valid_utf8"])
                    self.assertTrue(e["roundtrip_single_token"])
                    self.assertGreaterEqual(e["byte_len"], 2)
                    for ch in e["text"]:
                        self.assertNotIn(
                            unicodedata.category(ch),
                            {"Cc", "Cf", "Zl", "Zp", "Cs", "Co"},
                        )

    def test_curated_and_result_token_ids_are_unique_and_aligned(self) -> None:
        curated = load("tokens50.json")
        results = load("results50.json")
        self.assertEqual(len(curated), 50)
        self.assertEqual(len(results), 50)
        self.assertEqual(len({e["token_id"] for e in curated}), 50)
        self.assertEqual(len({e["token_id"] for e in results}), 50)
        self.assertEqual([e["token_id"] for e in curated],
                         [e["token_id"] for e in results])
        self.assertEqual(sum(1 for r in results if r["correct"]), 48)
        for r in results:
            with self.subTest(token_id=r["token_id"]):
                self.assertEqual(r["correct"], r["got"] == r["expected"])
                self.assertEqual(r["text"], r["expected"])

    def test_report_and_top20_present(self) -> None:
        self.assertIn("48/50", (ROOT / "REPORT.md").read_text(encoding="utf-8"))
        text = (ROOT / "top20.txt").read_text(encoding="utf-8")
        self.assertIn("TOP 20", text)
        self.assertIn("179041", text)


class SelectionLogicTest(unittest.TestCase):
    def test_classify_roundtrip_with_stub_encoder(self) -> None:
        try:
            import select_tokens
        except ImportError as exc:  # pragma: no cover
            self.skipTest(f"tiktoken not installed: {exc}")

        class StubEnc:
            def __init__(self, data: dict[int, bytes]) -> None:
                self.data = data

            def encode(self, s: str, disallowed_special=()):
                for tid, b in self.data.items():
                    if b.decode("utf-8") == s:
                        return [tid]
                return [0, 1]

            def decode_single_token_bytes(self, tid: int) -> bytes:
                return self.data[tid]

        raw = " Հայաստանը".encode("utf-8")
        enc = StubEnc({7: raw})
        row = select_tokens.classify(enc, raw, 7)
        self.assertEqual(row["token_id"], 7)
        self.assertEqual(row["rank"], 7)
        self.assertTrue(row["valid_utf8"])
        self.assertTrue(row["roundtrip_single_token"])
        self.assertEqual(row["text"], " Հայաստանը")
        self.assertEqual(row["byte_len"], len(raw))

    def test_transportable_filter(self) -> None:
        try:
            import select_tokens
        except ImportError as exc:  # pragma: no cover
            self.skipTest(f"tiktoken not installed: {exc}")

        self.assertTrue(select_tokens.TRANSPORTABLE(" hello"))
        self.assertTrue(select_tokens.TRANSPORTABLE(" Հայաստանը"))
        self.assertFalse(select_tokens.TRANSPORTABLE("   "))
        self.assertFalse(select_tokens.TRANSPORTABLE(""))
        self.assertFalse(select_tokens.TRANSPORTABLE("a\nb"))
        self.assertFalse(select_tokens.TRANSPORTABLE("a\u200bb"))


if __name__ == "__main__":
    unittest.main()
