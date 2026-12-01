"""Normalized records and explicit source-loading status."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from typing import Any, Mapping


@dataclass(frozen=True)
class IngestRecord:
    """A normalized text record with provenance and its source's load status."""

    text: str
    source: str
    timestamp: datetime | None = None
    metadata: Mapping[str, Any] = field(default_factory=dict)
    source_status: str = "available"
    record_type: str = "text"
    record_id: str | None = None


@dataclass
class IngestResult:
    """Records returned by an adapter, plus explicit coverage and limitations."""

    source: str
    status: str
    records: list[IngestRecord] = field(default_factory=list)
    limitations: list[str] = field(default_factory=list)
