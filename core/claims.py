"""Heuristic claim signals and evidence coverage without unsupported verdicts."""

from __future__ import annotations

import re
from datetime import date
from typing import Any, Sequence

from ingest.models import IngestRecord


TOKEN_PATTERN = re.compile(r"[^\W_]{2,}(?:[-'’][^\W_]+)*", re.UNICODE)
NUMBER_PATTERN = re.compile(
    r"(?<![\w./])[+-]?\d+(?:[.,]\d+)?\s?%?(?![\w./])"
)
DATE_PATTERN = re.compile(
    r"(?<!\d)(?:\d{4}-\d{2}-\d{2}|\d{1,2}[./]\d{1,2}[./]\d{4})(?!\d)"
)
ENTITY_PATTERN = re.compile(
    r"(?<!\w)(?:[A-ZА-ЯІЇЄҐ][\w'’.-]*"
    r"(?:\s+[A-ZА-ЯІЇЄҐ][\w'’.-]*){0,3})(?!\w)",
    re.UNICODE,
)
STOP_WORDS = {
    "and", "are", "as", "at", "by", "for", "from", "in", "is", "it", "of",
    "on", "that", "the", "this", "to", "was", "were", "with",
    "але", "або", "без", "була", "були", "було", "був", "для", "до", "його",
    "її", "їх", "коли", "може", "на", "над", "про", "та", "так",
    "у", "це", "цей", "що", "щоб", "як", "якщо", "the",
}
NEGATION_MARKERS = {
    "не", "ні", "немає", "нема", "жоден", "жодна", "жодного",
    "not", "no", "never", "without",
}


def _terms(text: str) -> list[str]:
    return list(
        dict.fromkeys(
            token
            for token in TOKEN_PATTERN.findall(text.casefold())
            if token not in STOP_WORDS
            and any(character.isalpha() for character in token)
        )
    )


def _dates(text: str) -> list[str]:
    found: list[str] = []
    for candidate in DATE_PATTERN.findall(text):
        try:
            if "-" in candidate:
                date.fromisoformat(candidate)
            else:
                day, month, year = re.split(r"[./]", candidate)
                date(int(year), int(month), int(day))
        except ValueError:
            continue
        found.append(candidate)
    return list(dict.fromkeys(found))


def extract_claim_signals(claim: str) -> dict[str, Any]:
    """Extract literal terms, capitalized spans, quantities, and calendar dates.

    Capitalized spans and word matching are intentionally heuristic, not NER,
    entity resolution, or linguistic analysis.
    """
    terms = _terms(claim)
    dates = _dates(claim)
    date_spans = [
        match.span()
        for match in DATE_PATTERN.finditer(claim)
        if match.group() in dates
    ]
    numbers = [
        match.group().strip()
        for match in NUMBER_PATTERN.finditer(claim)
        if not any(
            match.start() < date_end and match.end() > date_start
            for date_start, date_end in date_spans
        )
    ]
    entities = [
        match.group().strip()
        for match in ENTITY_PATTERN.finditer(claim)
        if _terms(match.group())
    ]
    return {
        "key_terms": terms,
        "entities_heuristic": list(dict.fromkeys(entities)),
        "numbers": list(dict.fromkeys(numbers)),
        "dates": dates,
        "negation_markers": [
            term for term in terms if term in NEGATION_MARKERS
        ],
    }


def _record_metadata(record: IngestRecord) -> dict[str, Any]:
    metadata = dict(record.metadata)
    reported_evidence = metadata.pop("reported_evidence", [])
    safe_metadata = {
        key: value
        for key, value in metadata.items()
        if isinstance(value, (str, int, float, bool, type(None), list, dict))
    }
    if reported_evidence:
        safe_metadata["reported_evidence_count"] = len(reported_evidence)
        safe_metadata["reported_evidence"] = reported_evidence[:5]
    return safe_metadata


def verify_claim(
    claim: str,
    *,
    context: str | None = None,
    sources: Sequence[str] | None = None,
    as_of_date: str | None = None,
    records: Sequence[IngestRecord] = (),
    data_status: str | None = None,
) -> dict[str, Any]:
    """Return repository/source context and explicit coverage signals.

    Matches, imported source verdicts, and evidence references are not treated
    as independently validated proof. This function therefore does not assign
    a truth verdict or calibrated confidence.
    """
    normalized_claim = claim.strip()
    if not normalized_claim:
        raise ValueError("claim must not be empty")
    if data_status is None:
        data_status = (
            "not_provided"
            if not records
            else (
                "partial"
                if any(record.source_status not in {"available", "loaded"} for record in records)
                else "available"
            )
        )

    signals = extract_claim_signals(normalized_claim)
    query_terms = set(signals["key_terms"])
    matched_records: list[tuple[int, IngestRecord, list[str]]] = []
    for record in records:
        overlap = sorted(query_terms & set(_terms(record.text)))
        if overlap:
            matched_records.append((len(overlap), record, overlap))
    matched_records.sort(
        key=lambda item: (-item[0], item[1].source, item[1].record_id or "")
    )

    evidence: list[dict[str, Any]] = []
    for _, record, matched_terms in matched_records[:20]:
        evidence.append(
            {
                "kind": record.record_type,
                "source": record.source,
                "record_id": record.record_id,
                "timestamp": record.timestamp.isoformat() if record.timestamp else None,
                "status": (
                    "reported_not_independently_checked"
                    if record.record_type == "reported_factcheck"
                    else "context_only"
                ),
                "text_excerpt": record.text[:500],
                "matched_terms": matched_terms,
                "source_status": record.source_status,
                "metadata": _record_metadata(record),
            }
        )

    evidence.extend(
        {
            "kind": "provided_source",
            "reference": source,
            "status": "not_checked",
        }
        for source in (sources or ())
    )

    exact_reported_verdicts = {
        str(record.metadata["reported_verdict"]).strip().casefold()
        for _, record, _ in matched_records
        if record.record_type == "reported_factcheck"
        and record.metadata.get("reported_verdict")
        and str(record.metadata.get("claim", "")).strip().casefold()
        == normalized_claim.casefold()
    }
    has_external_evidence = any(
        record.record_type == "reported_factcheck"
        and record.metadata.get("reported_evidence_count", 0)
        for _, record, _ in matched_records
    )
    incomplete_records = [
        record
        for record in records
        if record.source_status not in {"available", "loaded"}
        or record.metadata.get("incomplete") is True
    ]

    if not matched_records:
        evidence_coverage = "no_matching_records"
    elif has_external_evidence:
        evidence_coverage = "reported_evidence_present_unreviewed"
    else:
        evidence_coverage = "context_only"

    signals.update(
        {
            "matched_record_count": len(matched_records),
            "matched_sources": list(
                dict.fromkeys(record.source for _, record, _ in matched_records)
            ),
            "evidence_coverage": evidence_coverage,
            "source_reported_verdicts": sorted(exact_reported_verdicts),
            "inconsistent_source_reports": len(exact_reported_verdicts) > 1,
            "incomplete_record_count": len(incomplete_records),
            "data_status": data_status,
        }
    )

    limitations = [
        "Term overlap, capitalized spans, numbers, and dates are heuristic signals, not semantic claim understanding or named-entity recognition.",
        "No supplied source reference was fetched or authenticated.",
        "No claim has been independently confirmed or refuted; verdict remains unverified and confidence is null.",
    ]
    if matched_records:
        limitations.append(
            "Matched posts and report rows provide context only; mention frequency does not establish truth."
        )
    else:
        limitations.append("No matching records were found in the supplied corpus.")
    if has_external_evidence:
        limitations.append(
            "The source record reports an evidence chain, but this tool did not independently fetch or evaluate those sources."
        )
    if len(exact_reported_verdicts) > 1:
        limitations.append(
            "Source-reported verdict labels differ for an exact matching claim; this is a data inconsistency signal, not a resolved factual contradiction."
        )
    if incomplete_records:
        limitations.append(
            f"{len(incomplete_records)} supplied record(s) are marked incomplete or unavailable."
        )
    if data_status != "available":
        limitations.append(f"Data status: {data_status}.")
    if context:
        limitations.append("Supplied context was recorded but not independently checked.")
    if as_of_date:
        limitations.append("The supplied date is context only and was not verified.")

    return {
        "claim": normalized_claim,
        "verdict": "unverified",
        "confidence": None,
        "evidence": evidence,
        "limitations": limitations,
        "signals": signals,
    }
