"""Normalized records and contracts for local or future public registries."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field
from typing import Any, Protocol


@dataclass(frozen=True)
class RegistryFieldMap:
    """Names of canonical fields in a user-supplied export."""

    identifier: str = "identifier"
    name: str = "name"
    jurisdiction: str = "jurisdiction"
    entity_type: str = "entity_type"
    registry_status: str = "status"


@dataclass(frozen=True)
class RegistryEntry:
    """A normalized registry row whose contents have not been independently checked."""

    identifier: str | None
    name: str | None
    source: str
    jurisdiction: str | None = None
    entity_type: str | None = None
    registry_status: str | None = None
    fields: Mapping[str, Any] = field(default_factory=dict)
    verification_status: str = "unverified"

    def to_dict(self) -> dict[str, Any]:
        """Return JSON-compatible normalized fields and original row data."""
        return {
            "identifier": self.identifier,
            "name": self.name,
            "source": self.source,
            "jurisdiction": self.jurisdiction,
            "entity_type": self.entity_type,
            "registry_status": self.registry_status,
            "verification_status": self.verification_status,
            "fields": dict(self.fields),
        }


@dataclass
class RegistryLookupResult:
    """Lookup outcome distinguishes missing configuration from a genuine no-match."""

    query: str
    status: str
    source_status: str
    sources: list[str] = field(default_factory=list)
    matches: list[dict[str, Any]] = field(default_factory=list)
    limitations: list[str] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        """Return a structured result suitable for API or MCP serialization."""
        return {
            "query": self.query,
            "status": self.status,
            "source_status": self.source_status,
            "sources": self.sources,
            "match_count": len(self.matches),
            "matches": self.matches,
            "limitations": self.limitations,
        }


class RegistryLookup(Protocol):
    """A registry adapter that reports source and lookup status with each result."""

    def lookup(self, query: str) -> RegistryLookupResult:
        """Return source-attributed matches without claiming that they are proof."""
        ...
