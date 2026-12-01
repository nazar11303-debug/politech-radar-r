import unittest
from datetime import datetime, timezone

from core.claims import extract_claim_signals, verify_claim
from ingest.models import IngestRecord


class VerifyClaimTests(unittest.TestCase):
    def test_extracts_terms_entities_numbers_and_valid_dates(self):
        signals = extract_claim_signals(
            "Ukraine reported 42 incidents on 2026-03-01 and 31.02.2026."
        )

        self.assertIn("ukraine", signals["key_terms"])
        self.assertIn("Ukraine", signals["entities_heuristic"])
        self.assertEqual(signals["numbers"], ["42"])
        self.assertEqual(signals["dates"], ["2026-03-01"])

    def test_rejects_empty_claim(self):
        with self.assertRaises(ValueError):
            verify_claim("  ")

    def test_matching_report_terms_are_context_not_confirmation(self):
        record = IngestRecord(
            text="Ukraine 42 incidents",
            source="output/narrative_report.csv",
            metadata={"count": 3},
            record_type="aggregate_metric",
        )

        result = verify_claim("Ukraine reported 42 incidents", records=[record])

        self.assertEqual(result["verdict"], "unverified")
        self.assertIsNone(result["confidence"])
        self.assertEqual(result["signals"]["evidence_coverage"], "context_only")
        self.assertEqual(result["evidence"][0]["status"], "context_only")

    def test_detects_contextual_numeric_discrepancy_without_resolving_claim(self):
        claim = "Okhtyrka drone strike injured 12 people."
        records = [
            IngestRecord(
                text=claim,
                source="Channel A",
                metadata={"channel": "Channel A"},
                record_id="post-12",
            ),
            IngestRecord(
                text=(
                    "Okhtyrka drone strike injured 14 people, "
                    "including 5 children."
                ),
                source="Channel B",
                metadata={"channel": "Channel B"},
                record_id="post-14",
            ),
        ]

        result = verify_claim(claim, records=records)

        self.assertTrue(result["signals"]["contradiction_detected"])
        self.assertEqual(
            result["signals"]["numeric_discrepancies"][0]["values"],
            ["12", "14"],
        )
        self.assertEqual(
            result["signals"]["numeric_discrepancies"][0]["units"],
            ["people", "people"],
        )
        self.assertEqual(result["verdict"], "unverified")
        self.assertIsNone(result["confidence"])

    def test_equivalent_integer_and_decimal_values_are_not_discrepancies(self):
        claim = "Okhtyrka drone strike injured 12 people near the city center."
        records = [
            IngestRecord(text=claim, source="Channel A", record_id="post-12"),
            IngestRecord(
                text=(
                    "Okhtyrka drone strike injured 12.0 people "
                    "near the city center."
                ),
                source="Channel B",
                record_id="post-12-decimal",
            ),
        ]

        result = verify_claim(claim, records=records)

        self.assertFalse(result["signals"]["contradiction_detected"])
        self.assertEqual(result["signals"]["numeric_discrepancies"], [])
        self.assertEqual(result["verdict"], "unverified")
        self.assertIsNone(result["confidence"])

    def test_count_and_percentage_units_are_not_compared(self):
        claim = "Okhtyrka drone strike injured 12 people near the city center."
        for percentage in ("12%", "14%"):
            with self.subTest(percentage=percentage):
                records = [
                    IngestRecord(
                        text=claim,
                        source="Channel A",
                        record_id="count",
                    ),
                    IngestRecord(
                        text=(
                            "Okhtyrka drone strike injured "
                            f"{percentage} of people near the city center."
                        ),
                        source="Channel B",
                        record_id="percentage",
                    ),
                ]

                result = verify_claim(claim, records=records)

                self.assertFalse(result["signals"]["contradiction_detected"])
                self.assertEqual(
                    result["signals"]["numeric_discrepancies"],
                    [],
                )
                self.assertEqual(result["verdict"], "unverified")
                self.assertIsNone(result["confidence"])

    def test_unrelated_numbers_do_not_trigger_numeric_discrepancy(self):
        claim = "Okhtyrka drone strike injured 12 people."
        records = [
            IngestRecord(
                text=claim,
                source="Channel A",
                record_id="post-claim",
            ),
            IngestRecord(
                text=(
                    "Okhtyrka drone strike injured 12 people, "
                    "and 14 houses were damaged."
                ),
                source="Channel B",
                record_id="post-unrelated-count",
            ),
        ]

        result = verify_claim(claim, records=records)

        self.assertFalse(result["signals"]["contradiction_detected"])
        self.assertEqual(result["signals"]["numeric_discrepancies"], [])

    def test_no_matching_evidence_is_explicit(self):
        result = verify_claim("A unique claim without data")

        self.assertEqual(result["signals"]["evidence_coverage"], "no_matching_records")
        self.assertIn("No matching records were found in the supplied corpus.", result["limitations"])

    def test_reports_inconsistent_source_verdicts_and_incomplete_data(self):
        claim = "Ukraine reported 42 incidents"
        records = [
            IngestRecord(
                text=claim,
                source="Aisberg report A",
                metadata={"claim": claim, "reported_verdict": "True"},
                record_type="reported_factcheck",
            ),
            IngestRecord(
                text=claim,
                source="Aisberg report B",
                metadata={"claim": claim, "reported_verdict": "False"},
                record_type="reported_factcheck",
            ),
            IngestRecord(
                text="Ukraine reported incidents",
                source="incomplete fixture",
                timestamp=datetime.now(timezone.utc),
                source_status="unavailable",
            ),
        ]

        result = verify_claim(claim, records=records)

        self.assertEqual(result["signals"]["source_reported_verdicts"], ["false", "true"])
        self.assertTrue(result["signals"]["inconsistent_source_reports"])
        self.assertEqual(result["signals"]["incomplete_record_count"], 1)
        self.assertEqual(result["verdict"], "unverified")


if __name__ == "__main__":
    unittest.main()
