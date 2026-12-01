import tempfile
import unittest
from pathlib import Path

from ingest.repository import RepositoryAdapter
from mcp_server.repository import search_repository_data


class RepositorySearchTests(unittest.TestCase):
    def test_finds_literal_report_terms_and_labels_as_context(self):
        result = search_repository_data("Reuters", limit=3)

        self.assertEqual(result["status"], "searched")
        self.assertGreater(result["match_count"], 0)
        self.assertEqual(result["matches"][0]["status"], "aggregate_context_only")
        self.assertEqual(result["matches"][0]["source"], "output/narrative_report.csv")

    def test_rejects_invalid_limit_and_blank_query(self):
        with self.assertRaises(ValueError):
            search_repository_data("news", limit=0)
        with self.assertRaises(ValueError):
            search_repository_data(" ")

    def test_repository_adapter_reads_only_output_csv(self):
        with tempfile.TemporaryDirectory() as temporary_directory:
            root = Path(temporary_directory)
            output = root / "output"
            output.mkdir()
            (root / "data").mkdir()
            (root / "data" / "raw_posts.csv").write_text(
                "secret,ignored\n", encoding="utf-8"
            )
            (output / "narrative_report.csv").write_text(
                '"report_type","date","channel","item","count"\n'
                '"term","2026-01-02","all","public phrase","4"\n',
                encoding="utf-8",
            )

            result = RepositoryAdapter(output).load()

            self.assertEqual(result.status, "available")
            self.assertEqual(len(result.records), 1)
            self.assertEqual(result.records[0].text, "public phrase")
            self.assertEqual(result.records[0].metadata["count"], 4)


if __name__ == "__main__":
    unittest.main()
