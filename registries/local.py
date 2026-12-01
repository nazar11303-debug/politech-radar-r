"""Search caller-supplied registry exports without assuming an external API."""

from __future__ import annotations

import csv
import json
import unicodedata
from collections.abc import Iterator, Mapping
from pathlib import Path
from typing import Any

from registries.contracts import (
    RegistryEntry,
    RegistryFieldMap,
    RegistryLookupResult,
)


DEFAULT_MAX_RECORDS = 50_000
SUPPORTED_SUFFIXES = {".csv", ".json", ".jsonl"}


def _text(value: Any) -> str | None:
    if isinstance(value, bool) or value is None:
        return None
    if isinstance(value, (str, int, float)):
        text = str(value).strip()
        return text or None
    return None


def _searchable_values(
    value: Any, prefix: str = ""
) -> Iterator[tuple[str, str]]:
    if isinstance(value, Mapping):
        for key, child in value.items():
            path = f"{prefix}.{key}" if prefix else str(key)
            yield from _searchable_values(child, path)
    elif isinstance(value, list):
        for index, child in enumerate(value):
            yield from _searchable_values(child, f"{prefix}[{index}]")
    else:
        text = _text(value)
        if text is not None:
            yield prefix, text


def _normalize(value: Mapping[str, Any], source: str, fields: RegistryFieldMap) -> RegistryEntry:
    return RegistryEntry(
        identifier=_text(value.get(fields.identifier)),
        name=_text(value.get(fields.name)),
        source=source,
        jurisdiction=_text(value.get(fields.jurisdiction)),
        entity_type=_text(value.get(fields.entity_type)),
        registry_status=_text(value.get(fields.registry_status)),
        fields=dict(value),
    )


class LocalRegistryAdapter:
    """Load explicitly provided CSV, JSON, or JSONL registry exports.

    A directory lookup examines its immediate, non-hidden files with supported
    suffixes only. It never searches the network or infers official status from
    a row's presence in a local export.
    """

    def __init__(
        self,
        path: str | Path | None = None,
        *,
        field_map: RegistryFieldMap | None = None,
        records_key: str = "records",
        max_records: int = DEFAULT_MAX_RECORDS,
    ) -> None:
        if not 1 <= max_records <= DEFAULT_MAX_RECORDS:
            raise ValueError(f"max_records must be between 1 and {DEFAULT_MAX_RECORDS}")
        if not records_key:
            raise ValueError("records_key must not be empty")
        self.path = Path(path) if path is not None else None
        self.field_map = field_map or RegistryFieldMap()
        self.records_key = records_key
        self.max_records = max_records

    def lookup(self, query: str) -> RegistryLookupResult:
        """Find literal case-insensitive matches in the supplied export only."""
        normalized_query = unicodedata.normalize("NFKC", query.strip()).casefold()
        if not normalized_query:
            raise ValueError("query must not be empty")
        if self.path is None:
            return RegistryLookupResult(
                query=query,
                status="not_configured",
                source_status="not_configured",
                limitations=["Provide a local file or directory; no remote registry is configured."],
            )
        if not self.path.exists():
            return RegistryLookupResult(
                query=query,
                status="unavailable",
                source_status="unavailable",
                limitations=[f"The supplied registry path does not exist: {self.path.name}"],
            )

        files = self._files()
        if not files:
            return RegistryLookupResult(
                query=query,
                status="unavailable",
                source_status="unavailable",
                limitations=["No supported, non-hidden CSV, JSON, or JSONL files were found."],
            )

        entries: list[RegistryEntry] = []
        parse_errors: list[str] = []
        truncated = False
        for path in files:
            source = self._source_name(path)
            try:
                row_iterator = self._rows(path)
                for row_number, row in enumerate(row_iterator, start=1):
                    if len(entries) >= self.max_records:
                        truncated = True
                        break
                    if not isinstance(row, Mapping):
                        parse_errors.append(f"{source}: row {row_number} is not an object")
                        continue
                    entries.append(_normalize(row, source, self.field_map))
            except (OSError, csv.Error, json.JSONDecodeError, UnicodeDecodeError, ValueError) as error:
                parse_errors.append(f"{source}: {type(error).__name__}")
            if truncated:
                break

        source_status = "partial" if parse_errors or truncated else "available"
        matches: list[dict[str, Any]] = []
        for entry in entries:
            matched_fields = [
                field_name
                for field_name, value in _searchable_values(entry.fields)
                if normalized_query
                in unicodedata.normalize("NFKC", value).casefold()
            ]
            if matched_fields:
                match = entry.to_dict()
                match["matched_fields"] = list(dict.fromkeys(matched_fields))
                matches.append(match)

        if matches:
            status = "unverified"
        elif source_status == "partial":
            status = "partial"
        else:
            status = "no_match"

        limitations = [
            "A local-file match is unverified and is not proof of identity, current registration, or official registry status.",
            "A no_match result applies only to the supplied files and is not evidence that no registry record exists.",
        ]
        if source_status == "partial":
            limitations.append(
                f"The export is incomplete: {len(parse_errors)} malformed/read error(s); truncated={truncated}."
            )
        return RegistryLookupResult(
            query=query,
            status=status,
            source_status=source_status,
            sources=[self._source_name(path) for path in files],
            matches=matches,
            limitations=limitations,
        )

    def _files(self) -> list[Path]:
        assert self.path is not None
        if self.path.is_file():
            return [self.path] if self.path.suffix.casefold() in SUPPORTED_SUFFIXES else []
        if self.path.is_dir():
            return sorted(
                path
                for path in self.path.iterdir()
                if path.is_file()
                and not path.name.startswith(".")
                and path.suffix.casefold() in SUPPORTED_SUFFIXES
            )
        return []

    def _source_name(self, path: Path) -> str:
        if self.path is not None and self.path.is_dir():
            return path.relative_to(self.path).as_posix()
        return path.name

    def _rows(self, path: Path) -> Iterator[Mapping[str, Any] | Any]:
        suffix = path.suffix.casefold()
        if suffix == ".csv":
            with path.open("r", encoding="utf-8-sig", newline="") as file:
                yield from csv.DictReader(file)
            return
        if suffix == ".jsonl":
            with path.open("r", encoding="utf-8-sig") as file:
                for line in file:
                    if line.strip():
                        yield json.loads(line)
            return

        with path.open("r", encoding="utf-8-sig") as file:
            payload = json.load(file)
        if isinstance(payload, dict) and self.records_key in payload:
            records = payload[self.records_key]
            if not isinstance(records, list):
                raise ValueError(f"JSON key {self.records_key!r} must contain a list")
            yield from records
        elif isinstance(payload, list):
            yield from payload
        elif isinstance(payload, dict):
            yield payload
        else:
            raise ValueError("JSON root must be an object or array")
