"""Official MCP Python SDK server entry point for Politech Radar R outputs."""

from __future__ import annotations

import os

from mcp.server import MCPServer

from core.claims import verify_claim as assess_claim
from ingest.aisberg import AisbergDatasetAdapter
from ingest.newsagent import NEWSAGENT_FEED_URL, NewsAgentAdapter
from ingest.repository import load_repository_records
from mcp_server.repository import search_repository_data


mcp = MCPServer("politech-radar-r")


@mcp.tool()
def verify_claim(
    claim: str,
    context: str | None = None,
    sources: list[str] | None = None,
    as_of_date: str | None = None,
) -> dict[str, object]:
    """Assess a claim conservatively using local report matches only.

    This tool does not access the internet or verify supplied sources. The
    verdict remains unverified unless independently reviewed evidence is added.
    """
    repository = load_repository_records()
    return assess_claim(
        claim,
        context=context,
        sources=sources,
        as_of_date=as_of_date,
        records=repository.records,
        data_status=repository.status,
    )


@mcp.tool()
def search_repository(query: str, limit: int = 10) -> dict[str, object]:
    """Search tracked aggregate reports for literal matching terms."""
    return search_repository_data(query, limit=limit)


@mcp.tool()
def ingest_aisberg(
    path: str | None = None,
    url: str | None = None,
    max_records: int = 2000,
) -> dict[str, object]:
    """Load an explicitly supplied Aisberg JSONL snapshot or cluster JSON file."""
    result = AisbergDatasetAdapter(
        path=path,
        url=url,
        max_records=max_records,
    ).load()
    return {
        "source": result.source,
        "status": result.status,
        "record_count": len(result.records),
        "records": [
            {
                "record_id": record.record_id,
                "record_type": record.record_type,
                "source": record.source,
                "timestamp": record.timestamp.isoformat() if record.timestamp else None,
                "text": record.text[:500],
                "metadata": dict(record.metadata),
            }
            for record in result.records[:20]
        ],
        "limitations": result.limitations,
    }


@mcp.tool()
def fetch_newsagent(
    params: dict[str, str | int] | None = None,
    path: str | None = None,
    url: str = NEWSAGENT_FEED_URL,
) -> dict[str, object]:
    """Load a local NewsAgent response or fetch its feed with configured credentials."""
    result = NewsAgentAdapter(
        api_key=os.environ.get("NEWSAGENT_API_KEY"),
        url=url,
        path=path,
        params=params,
    ).load()
    return {
        "source": result.source,
        "status": result.status,
        "record_count": len(result.records),
        "records": [
            {
                "record_id": record.record_id,
                "source": record.source,
                "timestamp": record.timestamp.isoformat() if record.timestamp else None,
                "text": record.text[:500],
                "metadata": dict(record.metadata),
            }
            for record in result.records[:20]
        ],
        "limitations": result.limitations,
    }


def main() -> None:
    """Start the MCP server over stdio for a local assistant host."""
    mcp.run()


if __name__ == "__main__":
    main()
