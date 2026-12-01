"""Read aggregate CSV outputs only; never discover or open ignored raw inputs."""

from __future__ import annotations

import csv
from datetime import datetime, timezone
from pathlib import Path
from typing import Iterator

from ingest.models import IngestRecord, IngestResult


REPOSITORY_ROOT = Path(__file__).resolve().parents[1]
OUTPUT_DIRECTORY = REPOSITORY_ROOT / "output"


class RepositoryAdapter:
    """Load available CSV summaries from ``output/`` without reading raw posts."""

    def __init__(self, output_directory: Path = OUTPUT_DIRECTORY) -> None:
        self.output_directory = output_directory

    def iter_records(self) -> Iterator[IngestRecord]:
        """Yield aggregate output rows with their source fields preserved."""
        for path in sorted(self.output_directory.glob("*.csv")):
            source = path.relative_to(self.output_directory.parent).as_posix()
            with path.open("r", encoding="utf-8-sig", newline="") as file:
                reader = csv.DictReader(file)
                for row_number, row in enumerate(reader, start=2):
                    item = (row.get("item") or "").strip()
                    if not item:
                        continue
                    timestamp = None
                    raw_date = (row.get("date") or "").strip()
                    if raw_date:
                        try:
                            timestamp = datetime.strptime(raw_date, "%Y-%m-%d").replace(
                                tzinfo=timezone.utc
                            )
                        except ValueError:
                            timestamp = None
                    raw_count = (row.get("count") or "").strip()
                    try:
                        count: int | None = int(raw_count)
                    except ValueError:
                        count = None
                    metadata = {
                        "record_type": "aggregate_metric",
                        "report_type": row.get("report_type"),
                        "channel": row.get("channel"),
                        "count": count,
                        "row_number": row_number,
                    }
                    yield IngestRecord(
                        text=item,
                        source=source,
                        timestamp=timestamp,
                        metadata=metadata,
                        source_status="available",
                        record_type="aggregate_metric",
                        record_id=f"{path.name}:{row_number}",
                    )

    def load(self) -> IngestResult:
        """Load CSV summaries; distinguish absent output from an empty report."""
        if not self.output_directory.is_dir():
            return IngestResult(
                source="repository outputs",
                status="unavailable",
                limitations=[f"Output directory is missing: {self.output_directory}"],
            )
        files = sorted(self.output_directory.glob("*.csv"))
        if not files:
            return IngestResult(
                source="repository outputs",
                status="unavailable",
                limitations=["No CSV analysis outputs were found in output/."],
            )
        records = list(self.iter_records())
        return IngestResult(
            source="repository outputs",
            status="available",
            records=records,
            limitations=[
                "Only CSV files in output/ are read; data/ and ignored raw-post files are not accessed.",
                "Rows describe aggregate analysis, not claim-level primary evidence.",
            ],
        )


def load_repository_records() -> IngestResult:
    """Convenience entry point for the current repository outputs."""
    return RepositoryAdapter().load()
