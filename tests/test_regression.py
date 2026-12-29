from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from venue_agent.clean import clean_venue
from venue_agent.decide import find_duplicate_copies
from venue_agent.draft import build_draft, check_draft
from venue_agent.extract import lookup_cache, note_sha256, validate_extraction
from venue_agent.pipeline import run


ROOT = Path(__file__).resolve().parent.parent
OFFER = {
    "snacks": [
        {"name": "Oat Bars", "sku": "OAT-BAR-12", "pack": "carton of 12", "price_myr": "RM38.00"},
        {"name": "Fruit Puree Pouches", "sku": "PUREE-PCH-24", "pack": "carton of 24", "price_myr": "RM62.00"},
    ],
    "workshop": {
        "name": "Little Food School",
        "duration_minutes": 60,
        "age_min": 4,
        "age_max": 10,
        "pilot": "For the first three months it is a pilot at no charge to the venue, once a month.",
    },
}


class RegressionTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls._tmpdir = tempfile.TemporaryDirectory()
        cls.result = run(llm_mode="cache", output_dir=Path(cls._tmpdir.name))
        cls.by_id = {item["venue"]["venue_id"]: item for item in cls.result["ranked"]}

    @classmethod
    def tearDownClass(cls):
        cls._tmpdir.cleanup()

    def test_duplicate_copy_is_rejected(self):
        row = self.by_id["V05"]
        self.assertEqual(row["decision"], "not_fit")
        self.assertIn("duplicate", row["flags"])

    def test_equal_duplicates_keep_only_one(self):
        first = clean_venue(
            {
                "venue_id": "A1",
                "name": "Same Play Cafe",
                "type_raw": "play cafe",
                "area": "TTDI",
                "cafe_model": "in-house",
                "age_range": "1-8",
                "price_note": "RM30",
                "weekly_visitors_est": "100",
                "contact": "a@example.com",
                "source_note": "Cafe on site.",
            }
        )
        second = dict(first)
        second["venue_id"] = "A2"
        copies = find_duplicate_copies([first, second])
        self.assertEqual(copies, {"A2"})

    def test_exclusive_supplier_needs_human(self):
        row = self.by_id["V03"]
        self.assertEqual(row["decision"], "needs_human")
        self.assertIn("exclusive_supplier", row["flags"])
        self.assertEqual(row["offer_angle"], "")

    def test_franchise_needs_human(self):
        row = self.by_id["V15"]
        self.assertEqual(row["decision"], "needs_human")
        self.assertIn("franchise", row["flags"])

    def test_permanently_closed_is_rejected(self):
        row = self.by_id["V21"]
        self.assertEqual(row["decision"], "not_fit")
        self.assertIn("closed", row["flags"])

    def test_unknown_cafe_can_still_fit_for_workshop(self):
        row = self.by_id["V13"]
        self.assertEqual(row["decision"], "fit")
        self.assertEqual(row["offer_angle"], "workshop only")
        self.assertIn("cafe_unknown", row["flags"])

    def test_fit_from_table_fields_can_be_high_confidence(self):
        row = self.by_id["V25"]
        self.assertEqual(row["decision"], "fit")
        if row["extract"]["llm_status"] == "llm_fallback":
            self.assertEqual(row["confidence"], "low")
        else:
            self.assertEqual(row["confidence"], "high")

    def test_manual_labels_match_module(self):
        disagreements = [row for row in self.result["comparison"] if row["agree"] == "no"]
        self.assertEqual(disagreements, [])

    def test_top_drafts_are_fit_and_match_offer_angle(self):
        top = [item for item in self.result["ranked"] if item.get("in_top8")]
        self.assertGreaterEqual(len(top), 1)
        self.assertLessEqual(len(top), 8)
        self.assertTrue(all(item["decision"] == "fit" for item in top))
        drafts = {item["venue_id"]: item for item in self.result["drafts"]}
        for item in top:
            draft = drafts[item["venue"]["venue_id"]]
            self.assertTrue(draft["grounding_ok"], draft["grounding_problems"])
            text = draft["text"]
            if item["offer_angle"] == "workshop only":
                self.assertIn("Workshop partnership", text)
                self.assertNotIn("Snack and workshop", text)
                self.assertNotIn("Oat Bars", text)
            if "email" not in item["venue"].get("contact_channels", []):
                self.assertNotIn("Subject:", text)

    def test_stale_cache_is_rejected_when_note_changes(self):
        cache = {
            "V01": {
                "note_sha256": note_sha256("old note"),
                "facts": {
                    "closed_status": "open",
                    "decision_maker": "venue",
                    "exclusive_fnb": False,
                    "cafe_operator": "in-house",
                    "notes_language": "en",
                    "evidence": ["old note"],
                },
            }
        }
        self.assertIsNone(lookup_cache(cache, "V01", "new note"))

    def test_invalid_model_output_is_rejected(self):
        parsed, error = validate_extraction({"closed_status": "maybe"})
        self.assertIsNone(parsed)
        self.assertTrue(error)

    def test_workshop_only_draft_check_catches_snack_subject(self):
        item = self.by_id["V02"]
        text = build_draft(item, OFFER).replace("Workshop partnership", "Snack and workshop partnership")
        problems = check_draft(text, item, OFFER)
        self.assertTrue(problems)


if __name__ == "__main__":
    unittest.main()
