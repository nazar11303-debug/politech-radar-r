"""Contract shared by transparent, provenance-preserving data adapters."""

from collections.abc import Iterator
from typing import Protocol

from ingest.models import IngestRecord


class RecordSource(Protocol):
    """A source adapter that yields normalized records with their provenance."""

    def iter_records(self) -> Iterator[IngestRecord]:
        """Yield records without inventing missing fields, sources, or status."""
        ...
