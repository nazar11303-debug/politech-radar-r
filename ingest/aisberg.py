"""Aisberg monthly JSONL and per-cluster JSON adapters."""

from __future__ import annotations

import json
from dataclasses import replace
from pathlib import Path
from typing import Any, IO
from urllib.error import HTTPError, URLError
from urllib.parse import urlsplit, urlunsplit
from urllib.request import Request, urlopen

from ingest.common import parse_timestamp
from ingest.models import IngestRecord, IngestResult


AISBERG_DATASET = (
    "https://huggingface.co/datasets/aisbergpublicorganization/"
    "telegram-news-ua-dataset"
)
DEFAULT_MAX_RECORDS = 2_000
MAX_RECORD_LIMIT = 100_000


def _safe_origin(value: str, *, is_url: bool) -> str:
    if not is_url:
        return Path(value).name
    parsed = urlsplit(value)
    return urlunsplit((parsed.scheme, parsed.netloc, parsed.path, "", ""))


def _monthly_records(
    payload: dict[str, Any], line_number: int, origin: str
) -> list[IngestRecord]:
    text = payload.get("post_text_redacted")
    channel = payload.get("channel")
    if not isinstance(text, str) or not isinstance(channel, str):
        raise ValueError("monthly record lacks documented channel/post_text_redacted fields")
    post_id = f"{origin}:{line_number}"
    records = [
        IngestRecord(
            text=text,
            source="Aisberg Telegram News UA",
            timestamp=parse_timestamp(payload.get("date")),
            metadata={
                "channel": channel,
                "dataset": AISBERG_DATASET,
                "record_type": "post",
            },
            source_status="available",
            record_type="post",
            record_id=post_id,
        )
    ]
    comments = payload.get("comments", [])
    if not isinstance(comments, list):
        raise ValueError("monthly record comments field is not a list")
    for comment_number, comment in enumerate(comments, start=1):
        if not isinstance(comment, dict) or not isinstance(comment.get("text"), str):
            continue
        records.append(
            IngestRecord(
                text=comment["text"],
                source="Aisberg Telegram News UA",
                timestamp=parse_timestamp(comment.get("time")),
                metadata={
                    "channel": channel,
                    "dataset": AISBERG_DATASET,
                    "record_type": "comment",
                    "author_pseudonym": comment.get("user_name"),
                    "parent_record_id": post_id,
                },
                source_status="available",
                record_type="comment",
                record_id=f"{post_id}:comment:{comment_number}",
            )
        )
    return records


def _cluster_records(payload: dict[str, Any], origin: str) -> list[IngestRecord]:
    factcheck = payload.get("factcheck")
    if not isinstance(factcheck, dict):
        raise ValueError("cluster JSON lacks the documented factcheck object")
    claim = factcheck.get("claim")
    if not isinstance(claim, str) or not claim.strip():
        raise ValueError("cluster factcheck object has no claim text")
    raw_evidence = factcheck.get("evidence", [])
    if not isinstance(raw_evidence, list):
        raise ValueError("cluster factcheck evidence field is not a list")
    reported_evidence = [
        {
            "url": item.get("url"),
            "source_name": item.get("source_name"),
            "published_at": item.get("published_at"),
            "stance": item.get("stance"),
        }
        for item in raw_evidence
        if isinstance(item, dict)
    ]
    return [
        IngestRecord(
            text=claim,
            source="Aisberg Telegram News UA",
            timestamp=parse_timestamp(payload.get("published_at")),
            metadata={
                "dataset": AISBERG_DATASET,
                "record_type": "reported_factcheck",
                "claim": claim,
                "reported_verdict": factcheck.get("verdict"),
                "reported_confidence": factcheck.get("confidence"),
                "reported_evidence_count": len(reported_evidence),
                "reported_evidence": reported_evidence,
                "analysis": factcheck.get("analysis"),
                "cluster_id": payload.get("cluster_id"),
                "origin": origin,
            },
            source_status="available",
            record_type="reported_factcheck",
            record_id=str(payload.get("cluster_id") or origin),
        )
    ]


class AisbergDatasetAdapter:
    """Read an explicitly supplied Aisberg dataset file or JSONL URL.

    The adapter never downloads a dataset by default. Local monthly snapshots
    and cluster JSON files are supported using the published dataset schema.
    """

    def __init__(
        self,
        *,
        path: str | Path | None = None,
        url: str | None = None,
        max_records: int = DEFAULT_MAX_RECORDS,
        timeout: float = 20,
    ) -> None:
        if path is not None and url is not None:
            raise ValueError("provide either path or url, not both")
        if not 1 <= max_records <= MAX_RECORD_LIMIT:
            raise ValueError(f"max_records must be between 1 and {MAX_RECORD_LIMIT}")
        if timeout <= 0:
            raise ValueError("timeout must be positive")
        self.path = Path(path) if path is not None else None
        self.url = url
        self.max_records = max_records
        self.timeout = timeout

    def load(self) -> IngestResult:
        """Load at most ``max_records`` post/comment records from the supplied source."""
        if self.path is None and self.url is None:
            return IngestResult(
                source="Aisberg Telegram News UA",
                status="not_configured",
                limitations=["Provide a local path or a direct JSONL/JSON URL to load data."],
            )
        is_url = self.url is not None
        location = self.url if is_url else str(self.path)
        assert location is not None
        origin = _safe_origin(location, is_url=is_url)
        if is_url:
            parsed = urlsplit(location)
            if parsed.scheme not in {"https", "http"} or not parsed.netloc:
                return IngestResult(
                    source="Aisberg Telegram News UA",
                    status="unavailable",
                    limitations=["The supplied source is not a valid HTTP(S) URL."],
                )
            request = Request(location, headers={"User-Agent": "politech-radar-r/0.1"})
            try:
                with urlopen(request, timeout=self.timeout) as response:
                    return self._load_stream(response, origin, is_jsonl=parsed.path.endswith(".jsonl"))
            except HTTPError as error:
                return IngestResult(
                    source="Aisberg Telegram News UA",
                    status="unavailable",
                    limitations=[f"HTTP source returned status {error.code}."],
                )
            except (URLError, TimeoutError, OSError) as error:
                return IngestResult(
                    source="Aisberg Telegram News UA",
                    status="unavailable",
                    limitations=[f"HTTP source could not be read ({type(error).__name__})."],
                )

        assert self.path is not None
        if not self.path.is_file():
            return IngestResult(
                source="Aisberg Telegram News UA",
                status="unavailable",
                limitations=[f"Local dataset file does not exist: {origin}"],
            )
        try:
            with self.path.open("r", encoding="utf-8") as file:
                return self._load_stream(file, origin, is_jsonl=self.path.suffix == ".jsonl")
        except OSError as error:
            return IngestResult(
                source="Aisberg Telegram News UA",
                status="unavailable",
                limitations=[f"Local dataset file could not be read ({type(error).__name__})."],
            )

    def _load_stream(
        self, stream: IO[Any], origin: str, *, is_jsonl: bool
    ) -> IngestResult:
        if not is_jsonl:
            try:
                payload = json.load(stream)
                if not isinstance(payload, dict):
                    raise ValueError("cluster JSON root must be an object")
                records = _cluster_records(payload, origin)
            except (json.JSONDecodeError, ValueError) as error:
                return IngestResult(
                    source="Aisberg Telegram News UA",
                    status="unavailable",
                    limitations=[f"Unsupported or invalid cluster JSON ({error})."],
                )
            return IngestResult(
                source="Aisberg Telegram News UA",
                status="available",
                records=records[: self.max_records],
                limitations=[
                    "Aisberg-reported verdict and evidence are imported as source data, not independently verified."
                ],
            )

        records: list[IngestRecord] = []
        malformed_lines = 0
        truncated = False
        for line_number, line in enumerate(stream, start=1):
            if not line.strip():
                continue
            try:
                payload = json.loads(line)
                if not isinstance(payload, dict):
                    raise ValueError("JSONL row must be an object")
                row_records = _monthly_records(payload, line_number, origin)
            except (json.JSONDecodeError, ValueError):
                malformed_lines += 1
                continue
            remaining = self.max_records - len(records)
            if len(row_records) > remaining:
                row_records = row_records[:remaining]
                truncated = True
            records.extend(row_records)
            if len(records) >= self.max_records:
                truncated = any(remaining_line.strip() for remaining_line in stream)
                break

        limitations = [
            "Aisberg records are de-identified research data; cite Aisberg and the CC BY 4.0 dataset when reusing them.",
            "Text and source metadata are contextual; this adapter does not validate the underlying claims.",
        ]
        if malformed_lines:
            limitations.append(f"Skipped {malformed_lines} malformed or unsupported JSONL line(s).")
        if truncated:
            limitations.append(f"Read limit reached at {self.max_records} record(s); the source is incomplete.")
        status = "partial" if malformed_lines or truncated else "available"
        records = [
            replace(record, source_status=status)
            for record in records
        ]
        return IngestResult(
            source="Aisberg Telegram News UA",
            status=status,
            records=records,
            limitations=limitations,
        )
