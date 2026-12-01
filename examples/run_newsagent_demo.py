"""Fetch NewsAgent records over MCP and pass a chosen claim to verify_claim."""

from __future__ import annotations

import anyio
import json
import re
import sys
from collections import defaultdict
from pathlib import Path
from typing import Any

from mcp import Client, StdioServerParameters


REPOSITORY_ROOT = Path(__file__).resolve().parents[1]
TOKEN_PATTERN = re.compile(r"[^\W_]{3,}", re.UNICODE)
MISSING_SOURCE_LABEL = "NewsAgent Data"


def _terms(text: str) -> set[str]:
    return set(TOKEN_PATTERN.findall(text.casefold()))


def _literal_matches(
    claim: str,
    records: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    claim_terms = _terms(claim)
    matches = []
    for record in records:
        record_terms = _terms(str(record.get("text") or ""))
        matched_terms = sorted(claim_terms & record_terms)
        if matched_terms:
            matches.append({**record, "matched_terms": matched_terms})
    return matches


async def run_demo(claim: str) -> None:
    server = StdioServerParameters(
        command=sys.executable,
        args=["-m", "mcp_server"],
        cwd=REPOSITORY_ROOT,
    )
    async with Client(server) as client:
        fetched = await client.call_tool(
            "fetch_newsagent",
            {"params": {"days": 1, "page_size": 100}},
        )
        if fetched.is_error:
            raise RuntimeError("fetch_newsagent returned an MCP tool error")
        fetch_result = fetched.structured_content
        if not isinstance(fetch_result, dict):
            raise RuntimeError("fetch_newsagent returned no structured result")

        records = fetch_result.get("records", [])
        if not isinstance(records, list):
            raise RuntimeError("fetch_newsagent records field was not a list")
        records = [record for record in records if isinstance(record, dict)]

        print("fetch_newsagent:")
        print(
            json.dumps(
                {
                    "status": fetch_result.get("status"),
                    "record_count": fetch_result.get("record_count"),
                    "records_returned_to_client": len(records),
                    "limitations": fetch_result.get("limitations", []),
                },
                ensure_ascii=False,
                indent=2,
            )
        )
        print("Visible records (MCP tool returns at most 20):")
        print(json.dumps(records, ensure_ascii=False, indent=2))

        matches = _literal_matches(claim, records)
        outlets_by_cluster: dict[str, set[str]] = defaultdict(set)
        for record in matches:
            metadata = record.get("metadata")
            if not isinstance(metadata, dict):
                continue
            cluster_id = metadata.get("cluster_id")
            outlet = record.get("source")
            if (
                cluster_id is not None
                and isinstance(outlet, str)
                and outlet
                and outlet != MISSING_SOURCE_LABEL
            ):
                outlets_by_cluster[str(cluster_id)].add(outlet)

        print("Literal term-overlap matches:")
        print(json.dumps(matches, ensure_ascii=False, indent=2))
        print(
            "Clusters with at least two reported outlets:",
            json.dumps(
                {
                    cluster_id: sorted(outlets)
                    for cluster_id, outlets in outlets_by_cluster.items()
                    if len(outlets) >= 2
                },
                ensure_ascii=False,
            ),
        )

        source_links = list(
            dict.fromkeys(
                str(record["metadata"]["link"])
                for record in matches
                if isinstance(record.get("metadata"), dict)
                and record["metadata"].get("link")
            )
        )
        context = (
            f"NewsAgent fetch status: {fetch_result.get('status')}. "
            "The following literal-term matches are context only: "
            f"{json.dumps(matches, ensure_ascii=False)}"
        )
        verification = await client.call_tool(
            "verify_claim",
            {
                "claim": claim,
                "context": context,
                "sources": source_links,
            },
        )
        if verification.is_error:
            raise RuntimeError("verify_claim returned an MCP tool error")
        verification_result = verification.structured_content
        if not isinstance(verification_result, dict):
            raise RuntimeError("verify_claim returned no structured result")
        print("verify_claim:")
        print(json.dumps(verification_result, ensure_ascii=False, indent=2))


def main() -> None:
    claim = input(
        "Enter one precise claim based on the displayed feed records "
        "(or a test claim if no records are configured): "
    ).strip()
    if not claim:
        raise SystemExit("A non-empty claim is required.")
    anyio.run(run_demo, claim)


if __name__ == "__main__":
    main()
