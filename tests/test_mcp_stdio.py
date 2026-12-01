import anyio
import sys
import unittest
from pathlib import Path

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

        anyio.run(exercise_server)


if __name__ == "__main__":
    unittest.main()
