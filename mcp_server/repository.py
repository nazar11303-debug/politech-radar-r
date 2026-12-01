"""Compatibility helpers exposing repository-output search to MCP tools."""

from __future__ import annotations

import re
from typing import Any

from ingest.repository import load_repository_records


TOKEN_PATTERN = re.compile(r"[^\W_]{2,}", re.UNICODE)


def _tokens(text: str) -> set[str]:
    return set(TOKEN_PATTERN.findall(text.casefold()))


def search_repository_data(query: str, limit: int = 10) -> dict[str, Any]:
    """Search loaded aggregate rows for literal token overlap."""
    normalized_query = query.strip()
    if not normalized_query:
        raise ValueError("query must not be empty")
    if not 1 <= limit <= 50:
        raise ValueError("limit must be between 1 and 50")

    query_tokens = _tokens(normalized_query)
    if not query_tokens:
        return {
            "query": normalized_query,
            "status": "no_searchable_terms",
            "matches": [],
            "limitations": ["The query contains no searchable words."],
        }

    result = load_repository_records()
    if result.status != "available":
        return {
            "query": normalized_query,
            "status": result.status,
            "matches": [],
            "limitations": result.limitations,
        }

    matches: list[dict[str, Any]] = []
    for record in result.records:
        matched_terms = sorted(query_tokens & _tokens(record.text))
        if not matched_terms:
            continue
        matches.append(
            {
                "source": record.source,
                "report_type": record.metadata.get("report_type"),
                "date": record.timestamp.date().isoformat() if record.timestamp else None,
                "channel": record.metadata.get("channel"),
                "item": record.text,
                "count": record.metadata.get("count"),
                "matched_terms": matched_terms,
                "status": "aggregate_context_only",
            }
        )

    matches.sort(
        key=lambda item: (
            -len(item["matched_terms"]),
            -(item["count"] if isinstance(item["count"], int) else -1),
            item["item"],
        )
    )
    return {
        "query": normalized_query,
        "status": "searched",
        "source": "output/*.csv",
        "match_count": len(matches),
        "matches": matches[:limit],
        "limitations": result.limitations
        + [
            "Search is literal token overlap, not semantic search.",
            "Counts are occurrences in aggregate analysis, not proof of the claim.",
        ],
    }
