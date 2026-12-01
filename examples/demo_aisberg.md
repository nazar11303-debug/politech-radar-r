# Aisberg sample: a reported-number discrepancy, not a fact-check

This case uses the local Aisberg snapshot to show two reports with different casualty counts. The analysis surfaces the discrepancy; it does not decide which count is correct.

## Dataset and method

- Dataset: [Aisberg Telegram News UA](https://huggingface.co/datasets/aisbergpublicorganization/telegram-news-ua-dataset), licensed CC BY 4.0 according to its Hugging Face dataset metadata.
- Source revision: `b0677c9455f44f0dac823f81e0007972582a6ff9`.
- Source file: [`data/08_2025.jsonl`](https://huggingface.co/datasets/aisbergpublicorganization/telegram-news-ua-dataset/resolve/b0677c9455f44f0dac823f81e0007972582a6ff9/data/08_2025.jsonl).
- Local snapshot: first 500 JSONL lines in `data/aisberg_sample.jsonl` (1,535,314 bytes; SHA-256 `f30d3d128c7a573cff18ea2511a7c6461b8c27353a9116676c00c508c8c21d2f`). The file is in ignored `data/` and is not committed.
- Ingestion of this snapshot returned `status=available`, with 500 post records and 6,898 comments. This describes the supplied slice only, not the completeness of the monthly dataset.
- `aisberg_sample.jsonl:<line>` below is the adapter's local, line-based `record_id`, not an upstream Aisberg identifier.
- The result below came from `core.claims.verify_claim(claim, records=ingest.records, data_status=ingest.status)`. The MCP server's `verify_claim` tool searches repository reports; it does not automatically ingest this Aisberg file.

## Знайдено суперечність у джерелах: 12 vs 14 поранених в Охтирці

**Claim (text from `aisberg_sample.jsonl:24`):**

> Через удар дронами армії Росії по Охтирці на Сумщині поранені 12 людей, серед них двоє дітей.

The local slice contains reports with both counts on 2025-08-20:

| Local record ID | Date | Channel | Excerpt |
|---|---|---|---|
| `aisberg_sample.jsonl:24` | 2025-08-20 | СУСПІЛЬНЕ НОВИНИ | “Через удар дронами армії Росії по Охтирці на Сумщині поранені **12 людей**, серед них двоє дітей.” |
| `aisberg_sample.jsonl:92` | 2025-08-20 | Україна Сейчас \| УС: новини, політика | “Цієї ночі через удари дронів по Охтирці на Сумщині поранено **14 людей**, серед них діти 5 місяців, 4 та 6 років.” |

These are brief excerpts from the redacted research snapshot. Similar 12-person and 14-person reports also appear at local lines 37 and 98 respectively; repeated posts are not proof of independent sourcing.

## Actual `verify_claim` result

The following is a field-selected excerpt from the real backend result for the claim above. `evidence` is not reproduced here; the two records surfaced by the discrepancy signal are shown in the table above.

```json
{
  "claim": "Через удар дронами армії Росії по Охтирці на Сумщині поранені 12 людей, серед них двоє дітей.",
  "verdict": "unverified",
  "confidence": null,
  "signals": {
    "key_terms": [
      "через", "удар", "дронами", "армії", "росії", "по", "охтирці",
      "сумщині", "поранені", "людей", "серед", "них", "двоє", "дітей"
    ],
    "entities_heuristic": ["Через", "Росії", "Охтирці", "Сумщині"],
    "numbers": ["12"],
    "dates": [],
    "negation_markers": [],
    "matched_record_count": 717,
    "matched_sources": ["Aisberg Telegram News UA"],
    "evidence_coverage": "context_only",
    "source_reported_verdicts": [],
    "inconsistent_source_reports": false,
    "incomplete_record_count": 0,
    "data_status": "available",
    "contradiction_detected": true,
    "numeric_discrepancies": [
      {
        "values": ["12", "14"],
        "units": ["людей", "людей"],
        "record_ids": ["aisberg_sample.jsonl:24", "aisberg_sample.jsonl:92"],
        "channels": [
          "СУСПІЛЬНЕ НОВИНИ",
          "Україна Сейчас | УС: новини, політика"
        ],
        "shared_context_terms": ["людей", "них", "охтирці", "серед", "сумщині"]
      }
    ]
  },
  "limitations": [
    "Term overlap, capitalized spans, numbers, and dates are heuristic signals, not semantic claim understanding or named-entity recognition.",
    "No supplied source reference was fetched or authenticated.",
    "No claim has been independently confirmed or refuted; verdict remains unverified and confidence is null.",
    "Matched posts and report rows provide context only; mention frequency does not establish truth.",
    "Different normalized numbers appear in records with overlapping claim terms and matching adjacent unit context; this is a possible discrepancy signal, not proof that the records describe the same event or that either value is correct."
  ]
}
```

`contradiction_detected=true` means that the claim's normalized number and a different normalized number occurred in separate records with overlapping claim terms and matching adjacent unit context. Equivalent forms such as `12` and `12.0` are treated as the same value; different units, such as a count and a percentage, are not compared. This is a lead for human review, not a factual contradiction adjudication. `matched_record_count=717` is broad lexical overlap, not 717 independent sources. The older `inconsistent_source_reports` field remains `false` because it compares exact imported fact-check verdict labels; it does not detect differences between numbers in ordinary posts.

The responsible conclusion is therefore **not** to select 12 or 14 as established fact. The sample shows a discrepancy in what these posts reported. It does not explain the difference or verify either figure against an official incident record or other primary source.

**Attribution:** Aisberg Telegram News UA dataset, [CC BY 4.0](https://huggingface.co/datasets/aisbergpublicorganization/telegram-news-ua-dataset). These are short contextual excerpts; retain attribution when reusing the dataset.
