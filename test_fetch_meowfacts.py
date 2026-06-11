#!/usr/bin/env python3
import unittest
from pathlib import Path

from fetch_meowfacts import (
    _extract_facts_array,
    _extract_metadata,
    parse_localization_file,
    validate_dataset,
)

REPO_ROOT = Path(__file__).resolve().parent.parent / "meowfacts"
ENG_US = REPO_ROOT / "src" / "models" / "localizations" / "eng-us.js"


class TestExtractFactsArray(unittest.TestCase):
    def test_basic(self):
        content = 'const facts = [\n  "cats are cool",\n  "dogs too"\n];'
        self.assertEqual(_extract_facts_array(content), ["cats are cool", "dogs too"])

    def test_trailing_comma(self):
        content = 'const facts = [\n  "cats are cool",\n  "dogs too",\n];'
        self.assertEqual(_extract_facts_array(content), ["cats are cool", "dogs too"])

    def test_single_element(self):
        content = 'const facts = [\n  "only one fact"\n];'
        self.assertEqual(_extract_facts_array(content), ["only one fact"])

    def test_unicode_preserved(self):
        content = 'const facts = [\n  "고양이는 귀엽다"\n];'
        self.assertEqual(_extract_facts_array(content), ["고양이는 귀엽다"])

    def test_escaped_double_quote_inside_string(self):
        content = 'const facts = [\n  "cats are \\"cool\\""\n];'
        result = _extract_facts_array(content)
        self.assertEqual(len(result), 1)
        self.assertIn("cool", result[0])

    def test_missing_array_returns_empty(self):
        self.assertEqual(_extract_facts_array('const langName = "english";'), [])

    def test_empty_string_returns_empty(self):
        self.assertEqual(_extract_facts_array(""), [])


class TestExtractMetadata(unittest.TestCase):
    _SAMPLE = """
const langName = "english",
  langISO = "eng",
  langLocale = "us",
  langLocaleName = "United States";
"""

    def test_all_fields_extracted(self):
        meta = _extract_metadata(self._SAMPLE)
        self.assertEqual(meta["langName"], "english")
        self.assertEqual(meta["langISO"], "eng")
        self.assertEqual(meta["langLocale"], "us")
        self.assertEqual(meta["langLocaleName"], "United States")

    def test_partial_metadata(self):
        meta = _extract_metadata('const langName = "french";')
        self.assertEqual(meta["langName"], "french")
        self.assertNotIn("langISO", meta)

    def test_empty_content_returns_empty_dict(self):
        self.assertEqual(_extract_metadata(""), {})


def _make_fact(**overrides) -> dict:
    fact = {
        "id": "eng-us-0001",
        "language_code": "eng-us",
        "language_name": "english",
        "language_iso": "eng",
        "language_locale": "us",
        "language_full_name": "english (United States)",
        "fact_index": 1,
        "text": "Cats sleep 16 to 18 hours per day.",
    }
    fact.update(overrides)
    return fact


def _make_dataset(facts: list) -> dict:
    return {
        "metadata": {
            "total_languages": 1,
            "total_facts": len(facts),
            "languages": [{"code": "eng-us", "fact_count": len(facts)}],
        },
        "facts": facts,
    }


class TestValidateDataset(unittest.TestCase):
    def test_clean_dataset_has_no_issues(self):
        self.assertEqual(validate_dataset(_make_dataset([_make_fact()])), [])

    def test_empty_text_flagged(self):
        issues = validate_dataset(_make_dataset([_make_fact(text="")]))
        self.assertTrue(any("empty text" in i for i in issues))

    def test_whitespace_only_text_flagged(self):
        issues = validate_dataset(_make_dataset([_make_fact(text="   ")]))
        self.assertTrue(any("empty text" in i for i in issues))

    def test_total_fact_count_mismatch_flagged(self):
        dataset = _make_dataset([_make_fact()])
        dataset["metadata"]["total_facts"] = 99
        issues = validate_dataset(dataset)
        self.assertTrue(any("mismatch" in i for i in issues))

    def test_duplicate_ids_flagged(self):
        f1 = _make_fact(id="eng-us-0001", fact_index=1)
        f2 = _make_fact(id="eng-us-0001", fact_index=2, text="Another fact.")
        issues = validate_dataset(_make_dataset([f1, f2]))
        self.assertTrue(any("duplicate" in i.lower() for i in issues))

    def test_missing_required_key_flagged(self):
        fact = _make_fact()
        del fact["text"]
        issues = validate_dataset(_make_dataset([fact]))
        self.assertTrue(any("missing keys" in i for i in issues))

    def test_per_language_count_mismatch_flagged(self):
        dataset = _make_dataset([_make_fact()])
        dataset["metadata"]["languages"][0]["fact_count"] = 50
        issues = validate_dataset(dataset)
        self.assertTrue(any("eng-us" in i for i in issues))


class TestParseLocalizationFile(unittest.TestCase):
    def setUp(self):
        if not ENG_US.exists():
            self.skipTest("meowfacts repo not present")

    def test_parses_eng_us(self):
        result = parse_localization_file(ENG_US)
        self.assertIsNotNone(result)
        self.assertEqual(result["code"], "eng-us")
        self.assertEqual(result["iso_code"], "eng")
        self.assertGreater(result["fact_count"], 0)
        self.assertEqual(len(result["facts"]), result["fact_count"])

    def test_all_facts_are_non_empty_strings(self):
        result = parse_localization_file(ENG_US)
        for fact in result["facts"]:
            self.assertIsInstance(fact, str)
            self.assertTrue(fact.strip(), f"Empty fact: {fact!r}")

    def test_nonexistent_file_returns_none(self):
        self.assertIsNone(parse_localization_file(Path("/nonexistent/localization.js")))


if __name__ == "__main__":
    unittest.main()
