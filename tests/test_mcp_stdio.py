import json
import sys
import tempfile
import unittest
from pathlib import Path

import anyio

from mcp import Client, StdioServerParameters


REPOSITORY_ROOT = Path(__file__).resolve().parents[1]


class MCPStdioIntegrationTests(unittest.TestCase):
    def test_tools_over_real_stdio_subprocess_session(self):
        async def exercise_server():
            server = StdioServerParameters(
                command=sys.executable,
                args=["-m", "mcp_server"],
                cwd=REPOSITORY_ROOT,
            )
            async with Client(server) as client:
                tools = await client.list_tools()
                tool_names = {tool.name for tool in tools.tools}
                self.assertEqual(
                    tool_names,
                    {
                        "verify_claim",
                        "search_repository",
                        "ingest_aisberg",
                        "fetch_newsagent",
                        "search_registry",
                        "inspect_media",
                    },
                )

                search = await client.call_tool(
                    "search_repository", {"query": "Reuters", "limit": 1}
                )
                self.assertFalse(search.is_error)
                self.assertEqual(search.structured_content["status"], "searched")

                verification = await client.call_tool(
                    "verify_claim", {"claim": "A claim with no primary source"}
                )
                self.assertFalse(verification.is_error)
                self.assertEqual(
                    verification.structured_content["verdict"], "unverified"
                )
                self.assertIsNone(
                    verification.structured_content["confidence"]
                )

                aisberg = await client.call_tool("ingest_aisberg", {})
                self.assertFalse(aisberg.is_error)
                self.assertEqual(
                    aisberg.structured_content["status"], "not_configured"
                )

                newsagent = await client.call_tool(
                    "fetch_newsagent", {"params": {"page_size": 1}}
                )
                self.assertFalse(newsagent.is_error)
                self.assertEqual(
                    newsagent.structured_content["status"], "not_configured"
                )

                unconfigured_registry = await client.call_tool(
                    "search_registry", {"query": "REG-42"}
                )
                self.assertFalse(unconfigured_registry.is_error)
                self.assertEqual(
                    unconfigured_registry.structured_content["status"],
                    "not_configured",
                )

                missing_media = await client.call_tool(
                    "inspect_media", {"path": "missing-media-fixture.png"}
                )
                self.assertFalse(missing_media.is_error)
                self.assertEqual(
                    missing_media.structured_content["status"], "unavailable"
                )
                self.assertEqual(
                    missing_media.structured_content["authenticity_status"],
                    "unverified",
                )

                with tempfile.TemporaryDirectory() as temporary_directory:
                    root = Path(temporary_directory)
                    registry_path = root / "export.json"
                    registry_path.write_text(
                        json.dumps(
                            {
                                "records": [
                                    {
                                        "registration": "REG-42",
                                        "organization": "Local Example",
                                    }
                                ]
                            }
                        ),
                        encoding="utf-8",
                    )
                    media_path = root / "sample.bin"
                    media_path.write_bytes(b"local media fixture")

                    registry = await client.call_tool(
                        "search_registry",
                        {
                            "query": "REG-42",
                            "path": str(registry_path),
                            "field_map": {
                                "identifier": "registration",
                                "name": "organization",
                            },
                        },
                    )
                    self.assertFalse(registry.is_error)
                    self.assertEqual(
                        registry.structured_content["status"], "unverified"
                    )
                    self.assertEqual(
                        registry.structured_content["matches"][0]["identifier"],
                        "REG-42",
                    )

                    media = await client.call_tool(
                        "inspect_media", {"path": str(media_path)}
                    )
                    self.assertFalse(media.is_error)
                    self.assertEqual(media.structured_content["status"], "available")
                    self.assertEqual(
                        media.structured_content["authenticity_status"],
                        "unverified",
                    )
                    self.assertEqual(len(media.structured_content["sha256"]), 64)

        anyio.run(exercise_server)


if __name__ == "__main__":
    unittest.main()
