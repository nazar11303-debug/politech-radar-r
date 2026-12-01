import hashlib
import json
import tempfile
import unittest
from pathlib import Path

from web_demo.app import (
    PRESET_CLAIM,
    analyze_claim,
    claim_outputs,
    inspect_media_file,
    registry_search,
)


class GradioDemoTests(unittest.TestCase):
    def test_claim_analysis_without_dataset_keeps_unverified_and_status(self):
        result = analyze_claim("A claim with no configured source")

        self.assertEqual(result["verdict"], "unverified")
        self.assertIsNone(result["confidence"])
        self.assertEqual(result["dataset_status"], "not_configured")
        self.assertEqual(result["signals"]["data_status"], "not_configured")
        self.assertEqual(result["evidence"], [])
        self.assertIn("No matching records", " ".join(result["limitations"]))

    def test_blank_claim_returns_input_error_without_failing(self):
        summary, signals, evidence, discrepancies, limitations = claim_outputs(" ")

        self.assertIn("Enter a non-empty claim", summary)
        self.assertEqual(signals, {})
        self.assertEqual(evidence, [])
        self.assertEqual(discrepancies, [])
        self.assertEqual(limitations["analysis"], ["No claim was analyzed."])

    def test_aisberg_preset_surfaces_12_vs_14_as_unverified(self):
        with tempfile.TemporaryDirectory() as temporary_directory:
            data_path = Path(temporary_directory) / "sample.jsonl"
            records = [
                {
                    "post_text_redacted": PRESET_CLAIM,
                    "channel": "Sample channel A",
                    "date": "2025-08-20",
                    "comments": [],
                },
                {
                    "post_text_redacted": (
                        "Цієї ночі через удари дронів по Охтирці на Сумщині "
                        "поранено 14 людей, серед них діти 5 місяців, 4 та 6 років."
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

    def test_media_inspection_handles_unconfigured_and_missing_files(self):
        not_configured = inspect_media_file(None)
        self.assertEqual(not_configured["status"], "not_configured")
        self.assertEqual(not_configured["authenticity_status"], "unverified")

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
