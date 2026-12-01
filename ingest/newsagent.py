"""NewsAgent Data feed adapter using its documented REST endpoint and key header."""

from __future__ import annotations

import json
from dataclasses import replace
from pathlib import Path
from typing import Any, Mapping
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode, urlsplit
from urllib.request import HTTPRedirectHandler, Request, build_opener

from ingest.common import parse_timestamp
from ingest.models import IngestRecord, IngestResult


NEWSAGENT_FEED_URL = "https://api.newsagentdata.com/v1/feed"
DOCUMENTED_PARAMETERS = {
    "language",
    "min_score",
    "country",
    "political_lean",
    "topic",
    "audience",
    "event_type",
    "days",
    "page",
    "page_size",
}


class _SameOriginRedirectHandler(HTTPRedirectHandler):
    """Prevent forwarding an API key to a different origin on redirect."""

    def redirect_request(self, request, file, code, message, headers, new_url):
        original = urlsplit(request.full_url)
        destination = urlsplit(new_url)
        if (
            original.scheme != destination.scheme
            or original.hostname != destination.hostname
            or original.port != destination.port
        ):
            return None
        return super().redirect_request(request, file, code, message, headers, new_url)


def _article_record(article: Mapping[str, Any], index: int) -> IngestRecord:
    title = article.get("title")
    content = article.get("content") or article.get("content_preview") or ""
    if not isinstance(title, str) or not title.strip():
        raise ValueError(f"article {index} has no documented title")
    if not isinstance(content, str):
        content = ""
    link = article.get("link")
    metadata = {
        key: article.get(key)
        for key in (
            "id",
            "urgency_score",
            "urgency_label",
            "political_lean",
            "topic_tags",
            "country_tags",
            "audience_tags",
            "event_type",
            "language",
            "cluster_id",
            "cluster_size",
        )
        if article.get(key) is not None
    }
    if link:
        metadata["link"] = link
    return IngestRecord(
        text=f"{title}\n{content}".strip(),
        source=str(article.get("source") or "NewsAgent Data"),
        timestamp=parse_timestamp(article.get("fetched_at")),
        metadata=metadata,
        source_status="available",
        record_type="news_article",
        record_id=str(article.get("id") or index),
    )


class NewsAgentAdapter:
    """Read a local documented response or call a configured NewsAgent feed.

    The API base URL, ``/v1/feed`` endpoint, query parameter names, and
    ``X-API-Key`` header follow the provider's published documentation.
    """

    def __init__(
        self,
        *,
        api_key: str | None = None,
        url: str = NEWSAGENT_FEED_URL,
        path: str | Path | None = None,
        params: Mapping[str, str | int] | None = None,
        timeout: float = 20,
    ) -> None:
        if timeout <= 0:
            raise ValueError("timeout must be positive")
        unknown_params = set(params or ()) - DOCUMENTED_PARAMETERS
        if unknown_params:
            raise ValueError(f"unsupported documented query parameter(s): {sorted(unknown_params)}")
        self.api_key = api_key
        self.url = url
        self.path = Path(path) if path is not None else None
        self.params = dict(params or {})
        self.timeout = timeout

    def load(self) -> IngestResult:
        """Fetch configured NewsAgent data or parse a local API response file."""
        if self.path is not None:
            return self._load_local()
        if not self.api_key:
            return IngestResult(
                source="NewsAgent Data",
                status="not_configured",
                limitations=["Provide NEWSAGENT_API_KEY or a local API response file."],
            )
        parsed = urlsplit(self.url)
        is_official_endpoint = (
            parsed.scheme == "https"
            and parsed.hostname == "api.newsagentdata.com"
            and parsed.path == "/v1/feed"
        )
        is_loopback_test_endpoint = (
            parsed.scheme == "http"
            and parsed.hostname in {"localhost", "127.0.0.1", "::1"}
        )
        if (
            not (is_official_endpoint or is_loopback_test_endpoint)
            or parsed.username is not None
            or parsed.password is not None
            or parsed.fragment
        ):
            return IngestResult(
                source="NewsAgent Data",
                status="unavailable",
                limitations=[
                    "Authenticated requests require the documented HTTPS feed endpoint; HTTP is allowed only on loopback."
                ],
            )
        query = urlencode(self.params)
        request_url = self.url + (("&" if parsed.query else "?") + query if query else "")
        request = Request(
            request_url,
            headers={"X-API-Key": self.api_key, "Accept": "application/json"},
        )
        try:
            opener = build_opener(_SameOriginRedirectHandler())
            with opener.open(request, timeout=self.timeout) as response:
                payload = json.load(response)
        except HTTPError as error:
            return IngestResult(
                source="NewsAgent Data",
                status="unavailable",
                limitations=[f"NewsAgent returned HTTP status {error.code}."],
            )
        except (URLError, TimeoutError, OSError) as error:
            return IngestResult(
                source="NewsAgent Data",
                status="unavailable",
                limitations=[f"NewsAgent request failed ({type(error).__name__})."],
            )
        except (json.JSONDecodeError, UnicodeDecodeError) as error:
            return IngestResult(
                source="NewsAgent Data",
                status="unavailable",
                limitations=[f"NewsAgent returned invalid JSON ({type(error).__name__})."],
            )
        return self._normalize_response(payload)

    def _load_local(self) -> IngestResult:
        assert self.path is not None
        if not self.path.is_file():
            return IngestResult(
                source="NewsAgent Data",
                status="unavailable",
                limitations=[f"Local NewsAgent response file does not exist: {self.path.name}"],
            )
        try:
            with self.path.open("r", encoding="utf-8") as file:
                if self.path.suffix == ".jsonl":
                    articles = [json.loads(line) for line in file if line.strip()]
                    payload: Any = {"articles": articles}
                else:
                    payload = json.load(file)
        except (OSError, json.JSONDecodeError, UnicodeDecodeError) as error:
            return IngestResult(
                source="NewsAgent Data",
                status="unavailable",
                limitations=[f"Local response could not be parsed ({type(error).__name__})."],
            )
        return self._normalize_response(payload, origin=self.path.name)

    def _normalize_response(self, payload: Any, *, origin: str = "NewsAgent API") -> IngestResult:
        if not isinstance(payload, dict) or not isinstance(payload.get("articles"), list):
            return IngestResult(
                source="NewsAgent Data",
                status="unavailable",
                limitations=["Response does not match the documented object containing an articles list."],
            )
        records: list[IngestRecord] = []
        invalid_articles = 0
        for index, article in enumerate(payload["articles"], start=1):
            if not isinstance(article, dict):
                invalid_articles += 1
                continue
            try:
                records.append(_article_record(article, index))
            except ValueError:
                invalid_articles += 1
        status = "partial" if invalid_articles else "available"
        records = [
            replace(record, source_status=status)
            for record in records
        ]
        return IngestResult(
            source="NewsAgent Data",
            status=status,
            records=records,
            limitations=[
                f"Data loaded from {origin}; NewsAgent classifications and scores are provider output, not independently verified.",
                *(
                    [f"Skipped {invalid_articles} article record(s) without the documented title field."]
                    if invalid_articles
                    else []
                ),
            ],
        )
