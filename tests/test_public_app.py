import os
import unittest
from pathlib import Path
from unittest.mock import patch

import app as public_app


class PublicDemoTests(unittest.TestCase):
    def test_dataset_path_uses_environment_or_relative_default(self):
        with patch.dict(os.environ, {}, clear=True):
            self.assertEqual(
                public_app.get_aisberg_path(),
                Path("data/aisberg_sample.jsonl"),
            )

        with patch.dict(os.environ, {"AISBERG_PATH": "custom/sample.jsonl"}, clear=True):
            self.assertEqual(
                public_app.get_aisberg_path(),
                Path("custom/sample.jsonl"),
            )

    def test_report_renders_metrics_discrepancy_and_highlighted_excerpt(self):
        report = {
            "claim": "Удар по Охтирці поранив 12 людей.",
            "verdict": "unverified",
            "confidence": None,
            "dataset_status": "available",
            "dataset_records_loaded": 2,
            "signals": {
                "matched_record_count": 717,
                "contradiction_detected": True,
                "numeric_discrepancies": [
                    {
                        "values": ["12", "14"],
                        "units": ["людей", "людей"],
                        "channels": ["СУСПІЛЬНЕ НОВИНИ", "Україна Сейчас"],
                    }
                ],
            },
            "evidence": [
                {
                    "record_type": "post",
                    "record_id": "sample.jsonl:24",
                    "timestamp": "2025-08-20T00:00:00+00:00",
                    "source": "Aisberg Telegram News UA",
                    "metadata": {"channel": "СУСПІЛЬНЕ НОВИНИ"},
                    "text_excerpt": (
                        "В Охтирці **поранені 12 людей**. "
                        "[повідомляють]([url]) Пошкоджено будинок."
                    ),
                    "matched_terms": ["Охтирці", "поранені", "по"],
                }
            ],
            "limitations": [
                "No claim has been independently confirmed or refuted; "
                "verdict remains unverified and confidence is null."
            ],
            "source_limitations": [],
        }

        rendered = public_app.render_report(report)

        self.assertIn("🟡 Не підтверджено", rendered)
        self.assertIn("Опрацьовано записів: 2", rendered)
        self.assertIn("Збігів за термінами: 717", rendered)
        self.assertIn("Confidence: null", rendered)
        self.assertIn("⚠️ Виявлено розбіжність у цифрах", rendered)
        self.assertIn("12 людей", rendered)
        self.assertIn("14 людей", rendered)
        self.assertIn("СУСПІЛЬНЕ НОВИНИ", rendered)
        self.assertIn("Україна Сейчас", rendered)
        self.assertIn('<strong class="matched-term">Охтирці</strong>', rendered)
        self.assertIn('<strong class="matched-term">поранені</strong>', rendered)
        self.assertIn("Пошкоджено будинок", rendered)
        self.assertNotIn(
            '<strong class="matched-term">по</strong>шкоджено',
            rendered,
        )
        self.assertIn("<ul>", rendered)
        self.assertIn("Обмеження", rendered)
        self.assertNotIn("[url]", rendered)
        self.assertNotIn("**", rendered)
        self.assertNotIn('"signals"', rendered)
        self.assertNotIn("raw_output", rendered)

    def test_missing_dataset_is_friendly_and_keeps_unverified_meaning(self):
        report = {
            "claim": "Твердження",
            "verdict": "unverified",
            "confidence": None,
            "dataset_status": "unavailable",
            "dataset_records_loaded": 0,
            "signals": {
                "matched_record_count": 0,
                "contradiction_detected": False,
                "numeric_discrepancies": [],
            },
            "evidence": [],
            "limitations": [],
            "source_limitations": [],
        }

        rendered = public_app.render_report(report)

        self.assertIn("⚪ Немає даних", rendered)
        self.assertIn("unverified", rendered)
        self.assertIn("Файл даних не знайдено", rendered)
        self.assertIn("AISBERG_PATH", rendered)
        self.assertNotIn("Traceback", rendered)

    def test_backend_exception_shows_warning_without_raising(self):
        class FakeProgress:
            def __init__(self):
                self.updates = []

            def __call__(self, value, desc=None):
                self.updates.append((value, desc))

        progress = FakeProgress()
        with (
            patch.object(public_app, "analyze_claim", side_effect=OSError("read failed")),
            patch.object(public_app.gr, "Warning") as warning,
            patch.object(public_app.LOGGER, "exception") as log_exception,
        ):
            rendered = public_app._run_analysis("A claim", progress)

        warning.assert_called_once()
        log_exception.assert_called_once()
        self.assertIn("Аналіз недоступний", rendered)
        self.assertNotIn("Traceback", rendered)
        self.assertEqual(progress.updates[0][0], 0.1)


if __name__ == "__main__":
    unittest.main()
