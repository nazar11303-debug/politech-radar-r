import json
import threading
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from tempfile import TemporaryDirectory

from ingest.aisberg import AisbergDatasetAdapter
from ingest.newsagent import NewsAgentAdapter


class FixtureHandler(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path == "/aisberg.jsonl":
            body = (
                '{"channel":"Public Channel","post_text_redacted":"A public post",'
                '"reactions":{},"comments":[{"user_name":"user_hash","text":"A comment",'
                '"time":1772323200000}],"date":1772323200000}\n'
            ).encode()
            self.send_response(200)
            self.end_headers()
            self.wfile.write(body)
            return
        if self.path == "/redirect":
            self.send_response(302)
            self.send_header("Location", "https://attacker.invalid/collect")
            self.end_headers()
            return
        if self.path == "/v1/feed?page_size=1" and self.headers.get("X-API-Key") == "test-only":
            body = json.dumps(
                {
                    "articles": [
                        {
                            "id": 42,
                            "title": "A documented feed item",
                            "source": "Example Outlet",
                            "link": "https://example.invalid/item",
                            "content_preview": "A local HTTP fixture.",
                            "fetched_at": "2026-01-02T03:04:05Z",
                            "urgency_score": 4,
                        }
                    ]
                }
            ).encode()
            self.send_response(200)
            self.end_headers()
            self.wfile.write(body)
            return
        self.send_response(404)
        self.end_headers()

    def log_message(self, _format, *_args):
        del _format, _args
        return


class IngestAdapterTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.server = ThreadingHTTPServer(("127.0.0.1", 0), FixtureHandler)
        cls.thread = threading.Thread(target=cls.server.serve_forever, daemon=True)
        cls.thread.start()
        cls.base_url = f"http://127.0.0.1:{cls.server.server_port}"

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()
        cls.thread.join(timeout=2)

    def test_aisberg_is_not_configured_without_path_or_url(self):
        result = AisbergDatasetAdapter().load()
        self.assertEqual(result.status, "not_configured")
        self.assertEqual(result.records, [])

    def test_aisberg_reads_local_jsonl_and_documented_post_and_comment_fields(self):
        with TemporaryDirectory() as temporary_directory:
            path = Path(temporary_directory) / "snapshot.jsonl"
            path.write_text(
                '{"channel":"Public Channel","post_text_redacted":"A public post",'
                '"reactions":{},"comments":[{"user_name":"user_hash","text":"A comment",'
                '"time":1772323200000}],"date":1772323200000}\n',
                encoding="utf-8",
            )

            result = AisbergDatasetAdapter(path=path).load()

        self.assertEqual(result.status, "available")
        self.assertEqual([record.record_type for record in result.records], ["post", "comment"])
        self.assertEqual(result.records[0].metadata["channel"], "Public Channel")
        self.assertEqual(result.records[1].metadata["author_pseudonym"], "user_hash")

    def test_aisberg_read_limit_reports_partial_only_when_rows_remain(self):
        with TemporaryDirectory() as temporary_directory:
            path = Path(temporary_directory) / "snapshot.jsonl"
            row = (
                '{"channel":"Public Channel","post_text_redacted":"A public post",'
                '"reactions":{},"comments":[],"date":1772323200000}'
            )
            path.write_text(row + "\n", encoding="utf-8")
            exact_result = AisbergDatasetAdapter(path=path, max_records=1).load()

            path.write_text(row + "\n" + row + "\n", encoding="utf-8")
            limited_result = AisbergDatasetAdapter(path=path, max_records=1).load()

        self.assertEqual(exact_result.status, "available")
        self.assertEqual(limited_result.status, "partial")
        self.assertEqual(limited_result.records[0].source_status, "partial")

    def test_aisberg_per_cluster_import_marks_reported_verdict_unverified(self):
        cluster = {
            "cluster_id": "cluster-1",
            "published_at": "2026-01-02T03:04:05Z",
            "factcheck": {
                "claim": "A report claim",
                "verdict": "Unverifiable",
                "confidence": 0.4,
                "evidence": [
                    {
                        "url": "https://example.invalid/source",
                        "source_name": "Example",
                        "stance": "unclear",
                    }
                ],
            },
        }
        with TemporaryDirectory() as temporary_directory:
            path = Path(temporary_directory) / "cluster.json"
            path.write_text(json.dumps(cluster), encoding="utf-8")

            result = AisbergDatasetAdapter(path=path).load()

        self.assertEqual(result.status, "available")
        self.assertEqual(result.records[0].record_type, "reported_factcheck")
        self.assertEqual(result.records[0].metadata["reported_verdict"], "Unverifiable")
        self.assertEqual(result.records[0].metadata["reported_evidence_count"], 1)
        self.assertTrue(result.limitations)

    def test_aisberg_performs_http_get_when_url_is_explicit(self):
        result = AisbergDatasetAdapter(url=f"{self.base_url}/aisberg.jsonl").load()

        self.assertEqual(result.status, "available")
        self.assertEqual(len(result.records), 2)

    def test_newsagent_is_not_configured_without_key_or_local_file(self):
        result = NewsAgentAdapter().load()
        self.assertEqual(result.status, "not_configured")
        self.assertEqual(result.records, [])

    def test_newsagent_loads_local_documented_response(self):
        payload = {
            "articles": [
                {
                    "id": 7,
                    "title": "Local response",
                    "content_preview": "Offline fixture",
                    "fetched_at": "2026-01-02T03:04:05Z",
                }
            ]
        }
        with TemporaryDirectory() as temporary_directory:
            path = Path(temporary_directory) / "response.json"
            path.write_text(json.dumps(payload), encoding="utf-8")

            result = NewsAgentAdapter(path=path).load()

        self.assertEqual(result.status, "available")
        self.assertEqual(result.records[0].record_id, "7")
        self.assertIn("Offline fixture", result.records[0].text)

    def test_newsagent_makes_authenticated_http_request_to_explicit_local_endpoint(self):
        result = NewsAgentAdapter(
            api_key="test-only",
            url=f"{self.base_url}/v1/feed",
            params={"page_size": 1},
        ).load()

        self.assertEqual(result.status, "available")
        self.assertEqual(len(result.records), 1)
        self.assertEqual(result.records[0].metadata["urgency_score"], 4)

    def test_newsagent_rejects_undocumented_query_parameters(self):
        with self.assertRaises(ValueError):
            NewsAgentAdapter(api_key="test-only", params={"invented": "value"})

    def test_newsagent_does_not_send_credentials_to_unverified_hosts(self):
        result = NewsAgentAdapter(
            api_key="test-only",
            url="https://attacker.invalid/v1/feed",
        ).load()

        self.assertEqual(result.status, "unavailable")
        self.assertIn("HTTPS feed endpoint", result.limitations[0])

    def test_newsagent_refuses_cross_origin_redirects(self):
        result = NewsAgentAdapter(
            api_key="test-only",
            url=f"{self.base_url}/redirect",
        ).load()

        self.assertEqual(result.status, "unavailable")
        self.assertIn("HTTP status 302", result.limitations[0])


if __name__ == "__main__":
    unittest.main()
