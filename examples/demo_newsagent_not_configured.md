# NewsAgent adapter: no-key status and safe run

This report records an actual MCP call made from the current environment. No API key was present, so the provider was not contacted and there are no real NewsAgent articles, outlets, or cross-source matches to report. No example response from the provider's docs is presented as live evidence.

## What the adapter supports

The implementation in `ingest/newsagent.py` and `mcp_server/server.py` supports:

- The documented `GET https://api.newsagentdata.com/v1/feed` endpoint, with the key in the `X-API-Key` header.
- `NEWSAGENT_API_KEY` as the only environment variable read by the server for this integration. The feed URL is an MCP tool argument, defaulting to the documented endpoint; **`NEWSAGENT_URL` is not read from the environment**.
- Documented feed parameters only: `language`, `min_score`, `country`, `political_lean`, `topic`, `audience`, `event_type`, `days`, `page`, and `page_size`. The adapter rejects other query parameters.
- Local documented JSON/JSONL response files as an offline alternative. This demo did not use a local response file.
- A structured response with an `articles` list. Records preserve the article title/text, source label, timestamp and selected metadata. The MCP tool returns the total `record_count` but exposes at most the first 20 records in its `records` array.
- Authenticated requests only to the documented HTTPS host and endpoint (or HTTP loopback for tests); cross-origin redirects are refused. Provider HTTP errors are returned as `unavailable`, not treated as empty search results.

NewsAgent's schema calls `source` a news outlet, not a Telegram channel. Its documentation says `source` may be null on the free tier. The adapter substitutes the generic label `NewsAgent Data` when an article has no source; that fallback is **not** an outlet and must not be counted as one. `cluster_id` and `cluster_size` are provider-supplied grouping metadata, not independent proof that outlets are independent or that a claim is true.

## Actual run in this environment

Environment inspection checked only whether the variable was present; no value was printed:

```text
NEWSAGENT_API_KEY configured: False
NEWSAGENT_URL configured: False
```

`NEWSAGENT_URL` is not an adapter setting; the server uses its default endpoint unless the MCP caller explicitly supplies the supported `url` argument. A real stdio MCP session called `fetch_newsagent` with `params={"page_size": 5}` and returned:

```json
{
  "source": "NewsAgent Data",
  "status": "not_configured",
  "record_count": 0,
  "records": [],
  "limitations": [
    "Provide NEWSAGENT_API_KEY or a local API response file."
  ]
}
```

Because the key was absent, the adapter returned before sending an HTTP request. Therefore there are no channels/outlets or article records from this run to enumerate.

The same real MCP session passed this pipeline-smoke-test claim to `verify_claim`:

> The NewsAgent feed returned reports about the same event from at least two distinct sources.

This is an operational test statement, not an assertion about an event in the world. The returned fields were:

```json
{
  "claim": "The NewsAgent feed returned reports about the same event from at least two distinct sources.",
  "verdict": "unverified",
  "confidence": null,
  "evidence": [],
  "limitations": [
    "Term overlap, capitalized spans, numbers, and dates are heuristic signals, not semantic claim understanding or named-entity recognition.",
    "No supplied source reference was fetched or authenticated.",
    "No claim has been independently confirmed or refuted; verdict remains unverified and confidence is null.",
    "No matching records were found in the supplied corpus.",
    "Supplied context was recorded but not independently checked."
  ],
  "signals": {
    "matched_record_count": 0,
    "matched_sources": [],
    "evidence_coverage": "no_matching_records",
    "source_reported_verdicts": [],
    "inconsistent_source_reports": false,
    "incomplete_record_count": 0,
    "data_status": "available"
  }
}
```

Here `data_status=available` describes the local repository corpus consulted by `verify_claim`; it does not mean NewsAgent was configured. The claim tool reads local aggregate report records, not the result set returned by `fetch_newsagent`. It records caller-supplied context as unchecked context and supplied links as `not_checked`; it does not turn them into evidence. Accordingly, the two tool outputs are shown together for inspection, but no NewsAgent article was used to support or refute the claim.

## Safe PowerShell run when a key is available

From the repository root, run the checked-in wrapper. It prompts for the key as a masked secure-string input, places it in the current PowerShell process environment only for the run, restores any previous value afterward, and never prints or writes it:

```powershell
.\examples\run_newsagent_demo.ps1
```

The wrapper starts [run_newsagent_demo.py](run_newsagent_demo.py), which:

1. Calls `fetch_newsagent` over a real local MCP stdio session with the documented `days=1` and `page_size=100` parameters (the MCP response displays at most 20 records).
2. Displays the returned records, then prompts for one precise claim based on those records.
3. Shows literal token-overlap records and any returned `cluster_id` with at least two distinct, non-fallback outlet labels. This is a discovery hint only; no semantic matching or source independence is established. If the provider withholds outlet names, the script will not count `NewsAgent Data` as an outlet.
4. Calls `verify_claim` with the exact claim, the match summary as context, and returned article links as source references. The verifier still reports `unverified`; it does not ingest NewsAgent records into its local evidence set.

For an explicit no-credential smoke test, run the Python helper directly with no `NEWSAGENT_API_KEY` set; `fetch_newsagent` should return `not_configured`, then the helper will prompt for a claim and call `verify_claim`:

```powershell
.\.venv\Scripts\python.exe .\examples\run_newsagent_demo.py
```

Do not paste a real key into a command, source file, MCP JSON config, report, or commit. To make a future report about a real event, use the actual returned article titles, timestamps, outlet labels, links, and cluster metadata; record the exact response status and retain the verdict as `unverified` unless primary sources are independently reviewed.

## Primary API documentation

- [NewsAgent Data API documentation](https://newsagentdata.com/documentation/) — endpoint, authentication header, supported feed parameters, article schema, and tier-dependent source fields.
- [Adapter implementation](../ingest/newsagent.py)
- [MCP tool registration](../mcp_server/server.py)
