import json
import tempfile
import unittest
from pathlib import Path

from registries import LocalRegistryAdapter, RegistryFieldMap


class LocalRegistryAdapterTests(unittest.TestCase):
    def test_missing_configuration_and_missing_path_are_distinct(self):
        self.assertEqual(
            LocalRegistryAdapter().lookup("example").status, "not_configured"
        )
        self.assertEqual(
            LocalRegistryAdapter("missing.json").lookup("example").status,
            "unavailable",
        )

    def test_local_json_lookup_is_normalized_and_remains_unverified(self):
        with tempfile.TemporaryDirectory() as temporary_directory:
            path = Path(temporary_directory) / "registry.json"
            path.write_text(
                json.dumps(
                    {
                        "records": [
                            {
                                "company_id": "UA-123",
                                "company_name": "Example Cooperative",
                                "region": "Kyiv",
                                "state": "active",
                            }
                        ]
                    }
                ),
                encoding="utf-8",
            )
            adapter = LocalRegistryAdapter(
                path,
                field_map=RegistryFieldMap(
                    identifier="company_id",
                    name="company_name",
                    jurisdiction="region",
                    registry_status="state",
                ),
            )

            result = adapter.lookup("ua-123")

        self.assertEqual(result.status, "unverified")
        self.assertEqual(result.source_status, "available")
        self.assertEqual(result.matches[0]["identifier"], "UA-123")
        self.assertEqual(result.matches[0]["name"], "Example Cooperative")
        self.assertEqual(result.matches[0]["verification_status"], "unverified")
        self.assertTrue(any("not proof" in item for item in result.limitations))

    def test_csv_and_jsonl_exports_are_searchable(self):
        with tempfile.TemporaryDirectory() as temporary_directory:
            directory = Path(temporary_directory)
            (directory / "people.csv").write_text(
                "identifier,name,status\n7,Olena Example,active\n",
                encoding="utf-8",
            )
            (directory / "entities.jsonl").write_text(
                '{"identifier":"8","name":"Northwind Group","status":"unknown"}\n',
                encoding="utf-8",
            )

            result = LocalRegistryAdapter(directory).lookup("northwind")

        self.assertEqual(result.status, "unverified")
        self.assertCountEqual(result.sources, ["people.csv", "entities.jsonl"])
        self.assertEqual(result.matches[0]["identifier"], "8")
        self.assertIn("name", result.matches[0]["matched_fields"])

    def test_no_match_is_limited_to_complete_supplied_export(self):
        with tempfile.TemporaryDirectory() as temporary_directory:
            path = Path(temporary_directory) / "registry.csv"
            path.write_text(
                "identifier,name\n1,Example Organization\n",
                encoding="utf-8",
            )

            result = LocalRegistryAdapter(path).lookup("absent")

        self.assertEqual(result.status, "no_match")
        self.assertEqual(result.source_status, "available")
        self.assertEqual(result.matches, [])
        self.assertIn("supplied files", " ".join(result.limitations))

    def test_malformed_jsonl_returns_partial_not_no_match(self):
        with tempfile.TemporaryDirectory() as temporary_directory:
            path = Path(temporary_directory) / "registry.jsonl"
            path.write_text(
                '{"identifier":"1","name":"Example"}\n'
                '{"malformed":\n'
                '{"identifier":"2","name":"Another"}\n',
                encoding="utf-8",
            )

            result = LocalRegistryAdapter(path).lookup("missing")

        self.assertEqual(result.status, "partial")
        self.assertEqual(result.source_status, "partial")
        self.assertEqual(result.matches, [])
        self.assertTrue(any("incomplete" in item for item in result.limitations))

    def test_rejects_blank_query_and_invalid_limit(self):
        with self.assertRaises(ValueError):
            LocalRegistryAdapter("registry.json").lookup(" ")
        with self.assertRaises(ValueError):
            LocalRegistryAdapter("registry.json", max_records=0)


if __name__ == "__main__":
    unittest.main()
