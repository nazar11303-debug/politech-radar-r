import hashlib
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from web_demo.app import (
    PRESET_CLAIM,
    analyze_claim,
    claim_outputs,
    inspect_media_file,
    media_outputs,
    registry_search,
    registry_outputs,
)


class GradioDemoTests(unittest.TestCase):
    def test_claim_analysis_without_dataset_keeps_unverified_and_status(self):
        result = analyze_claim("A claim with no configured source")
        report_html, _, _ = claim_outputs("A claim with no configured source")

        self.assertEqual(result["verdict"], "unverified")
        self.assertIsNone(result["confidence"])
        self.assertEqual(result["dataset_status"], "not_configured")
        self.assertEqual(result["signals"]["data_status"], "not_configured")
        self.assertEqual(result["evidence"], [])
        self.assertIn("No matching records", " ".join(result["limitations"]))
        self.assertIn("Немає доступного локального корпусу", report_html)
        self.assertNotIn("числової розбіжності не виявлено", report_html)

    def test_blank_claim_returns_input_error_without_failing(self):
        report_html, limitations, technical = claim_outputs(" ")

        self.assertIn("Введіть непорожній текст твердження", report_html)
        self.assertNotIn("числової розбіжності не виявлено", report_html)
        self.assertIn("Твердження не було проаналізовано", limitations)
        self.assertEqual(technical["signals"], {})
        self.assertEqual(technical["raw_output"]["evidence"], [])
        self.assertEqual(
            technical["limitations"],
            ["Твердження не було проаналізовано."],
        )

    def test_aisberg_preset_surfaces_12_vs_14_as_unverified(self):
        with tempfile.TemporaryDirectory() as temporary_directory:
            data_path = Path(temporary_directory) / "sample.jsonl"
            records = [
                {
                    "post_text_redacted": PRESET_CLAIM,
                    "channel": "Sample <b>channel A</b>",
                    "date": "2025-08-20",
                    "comments": [],
                },
                {
                    "post_text_redacted": (
                        "Цієї ночі **через удари дронів по Охтирці на Сумщині "
                        "поранено 14 людей**, серед них діти 5 місяців, 4 та "
                        "6 років, [повідомляють]([url]). "
                        "Окремо в Костянтинівці пошкоджено будинок."
                    ),
                    "channel": "Sample channel B",
                    "date": "2025-08-20",
                    "comments": [],
                },
            ]
            data_path.write_text(
                "\n".join(
                    json.dumps(record, ensure_ascii=False) for record in records
                ),
                encoding="utf-8",
            )

            result = analyze_claim(PRESET_CLAIM, data_path)
            report_html, limitations, technical = claim_outputs(
                PRESET_CLAIM,
                data_path,
            )

        self.assertEqual(result["dataset_status"], "available")
        self.assertEqual(result["verdict"], "unverified")
        self.assertIsNone(result["confidence"])
        self.assertTrue(result["signals"]["contradiction_detected"])
        discrepancy = result["numeric_discrepancies"][0]
        self.assertEqual(discrepancy["values"], ["12", "14"])
        self.assertEqual(discrepancy["units"], ["людей", "людей"])
        self.assertEqual(
            discrepancy["record_ids"],
            ["sample.jsonl:1", "sample.jsonl:2"],
        )

        self.assertIn('class="radar-status-card"', report_html)
        self.assertIn("Не підтверджено", report_html)
        self.assertIn("12 людей", report_html)
        self.assertIn("14 людей", report_html)
        self.assertIn("Sample &lt;b&gt;channel A&lt;/b&gt;", report_html)
        self.assertIn("Sample channel B", report_html)
        self.assertIn("Знайдені уривки", report_html)
        self.assertIn("2025-08-20", report_html)
        self.assertIn("запис № 1", report_html)
        self.assertIn("запис № 2", report_html)
        self.assertNotIn("sample.jsonl", report_html)
        self.assertNotIn("Костянтинівці", report_html)
        self.assertNotIn("matched_terms", report_html)
        self.assertNotIn("key_terms", report_html)
        self.assertNotIn("**", report_html)
        self.assertNotIn("<b>", report_html)
        self.assertNotIn("[url]", report_html)
        self.assertNotIn("[повідомляють]([url])", report_html)
        self.assertIn("Обмеження:", report_html)
        self.assertIn("Зіставлення слів", limitations)
        self.assertNotIn("717", report_html)
        self.assertTrue(technical["signals"]["contradiction_detected"])
        self.assertEqual(technical["raw_output"]["verdict"], "unverified")
        self.assertIn("signals", technical)
        self.assertIn("limitations", technical)
        self.assertEqual(technical["signals"]["matched_record_count"], 2)

        report_with_large_match_count = dict(result)
        report_with_large_match_count["signals"] = dict(result["signals"])
        report_with_large_match_count["signals"]["matched_record_count"] = 717
        with patch(
            "web_demo.app.analyze_claim",
            return_value=report_with_large_match_count,
        ):
            compact_html, _, compact_technical = claim_outputs(PRESET_CLAIM)
        self.assertNotIn("717", compact_html)
        self.assertEqual(compact_technical["signals"]["matched_record_count"], 717)

    def test_missing_explicit_aisberg_file_is_reported_not_raised(self):
        with tempfile.TemporaryDirectory() as temporary_directory:
            missing_path = Path(temporary_directory) / "missing.jsonl"
            result = analyze_claim(PRESET_CLAIM, missing_path)

        self.assertEqual(result["verdict"], "unverified")
        self.assertEqual(result["dataset_status"], "unavailable")
        self.assertEqual(result["signals"]["data_status"], "unavailable")
        self.assertIn("does not exist", " ".join(result["source_limitations"]))

    def test_registry_search_preserves_local_status_semantics(self):
        not_configured = registry_search("Example org", None)
        self.assertEqual(not_configured["status"], "not_configured")

        with tempfile.TemporaryDirectory() as temporary_directory:
            csv_path = Path(temporary_directory) / "registry.csv"
            csv_path.write_text(
                "identifier,name,status\nUA-1,Example org,active\n",
                encoding="utf-8",
            )
            match = registry_search("Example org", csv_path)
            no_match = registry_search("Absent entity", csv_path)
            unavailable = registry_search(
                "Example org", Path(temporary_directory) / "missing.csv"
            )

        self.assertEqual(match["status"], "unverified")
        self.assertEqual(no_match["status"], "no_match")
        self.assertEqual(unavailable["status"], "unavailable")

    def test_registry_output_is_readable_and_keeps_raw_json_separate(self):
        with tempfile.TemporaryDirectory() as temporary_directory:
            csv_path = Path(temporary_directory) / "registry.csv"
            csv_path.write_text(
                "identifier,name,status\nUA-1,Example org,active\n",
                encoding="utf-8",
            )
            markdown, technical = registry_outputs("Example org", csv_path)

        self.assertIn("## Результат пошуку в локальному реєстрі", markdown)
        self.assertIn("потребує незалежної перевірки (`unverified`)", markdown)
        self.assertIn("Example org", markdown)
        self.assertIn("UA-1", markdown)
        self.assertNotIn('"matches"', markdown)
        self.assertEqual(technical["raw_output"]["status"], "unverified")

    def test_media_inspection_handles_unconfigured_and_missing_files(self):
        not_configured = inspect_media_file(None)
        self.assertEqual(not_configured["status"], "not_configured")
        self.assertEqual(not_configured["authenticity_status"], "unverified")
        summary, technical = media_outputs(None)
        self.assertIn("Автентичність:** Не підтверджено (`unverified`)", summary)
        self.assertIn("не налаштоване (`not_configured`)", summary)
        self.assertNotIn('"sha256"', summary)
        self.assertEqual(technical["raw_output"]["status"], "not_configured")

        with tempfile.TemporaryDirectory() as temporary_directory:
            missing_path = Path(temporary_directory) / "missing.png"
            unavailable = inspect_media_file(missing_path)
            media_path = Path(temporary_directory) / "sample.bin"
            sample_bytes = b"measured local bytes"
            media_path.write_bytes(sample_bytes)
            inspected = inspect_media_file(media_path)

        self.assertEqual(unavailable["status"], "unavailable")
        self.assertEqual(unavailable["authenticity_status"], "unverified")
        self.assertIsNone(unavailable["sha256"])
        self.assertEqual(inspected["status"], "available")
        self.assertEqual(inspected["sha256"], hashlib.sha256(sample_bytes).hexdigest())
        self.assertEqual(inspected["authenticity_status"], "unverified")


if __name__ == "__main__":
    unittest.main()
