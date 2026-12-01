# Aisberg dataset slice: claim-context demo

This is a reproducible demonstration of local ingestion and heuristic claim matching, not a fact-check. No external source was fetched to validate any claim.

## Dataset and method

- Dataset: [Aisberg Telegram News UA](https://huggingface.co/datasets/aisbergpublicorganization/telegram-news-ua-dataset), licensed CC BY 4.0 according to its Hugging Face dataset metadata.
- Source revision: `b0677c9455f44f0dac823f81e0007972582a6ff9`.
- Source file: [`data/08_2025.jsonl`](https://huggingface.co/datasets/aisbergpublicorganization/telegram-news-ua-dataset/resolve/b0677c9455f44f0dac823f81e0007972582a6ff9/data/08_2025.jsonl).
- Local snapshot: the first 500 JSONL lines saved as `data/aisberg_sample.jsonl` (1,535,314 bytes; SHA-256 `f30d3d128c7a573cff18ea2511a7c6461b8c27353a9116676c00c508c8c21d2f`). The entire local `data/` directory is ignored by Git; the snapshot is not committed.
- Ingestion: `AisbergDatasetAdapter(path="data/aisberg_sample.jsonl", max_records=100000).load()` returned `status=available`, with 500 post records and 6,898 comment records. The adapter reported no malformed rows or record-limit truncation in this slice. `available` describes this local sample, not the completeness of the monthly dataset.
- Claim analysis: `core.claims.verify_claim(claim, records=ingest.records, data_status=ingest.status)` was run on the normalized sample records. This uses the backend functions directly: the MCP `verify_claim` tool currently searches repository report records and does not accept an Aisberg path or an ingestion result.

The record IDs below refer to line numbers in the 500-line local snapshot. Excerpts are source context from the supplied data, not independently authenticated evidence.

## Claim 1 — Druzhba pipeline

**Claim (verbatim from sample line 4):**

> 👀**Нафтопровід «Дружба» знову запущено**, – глава МЗС Угорщини.

**Signals returned**

- `key_terms`: `нафтопровід`, `дружба`, `знову`, `запущено`, `глава`, `мзс`, `угорщини`
- `entities_heuristic`: `Нафтопровід`, `Дружба`, `МЗС Угорщини.`
- `numbers`: `[]`; `dates`: `[]`
- `matched_record_count`: `78`; `evidence_coverage`: `context_only`; `data_status`: `available`

**Sample context**

- `aisberg_sample.jsonl:4`, 2025-08-19, Труха⚡️Україна: “Нафтопровід «Дружба» знову запущено … глава МЗС Угорщини.”
- `aisberg_sample.jsonl:5`, 2025-08-19, Україна Сейчас: reports that the pipeline was restarted after a strike on the Nikolske station.
- `aisberg_sample.jsonl:18`, 2025-08-20, Times of Ukraine: repeats that the pipeline was restarted.

**Result:** `verdict=unverified`, `confidence=null`.

**Limitations:** The claim itself is copied from a matched post, so that match is circular context, not confirmation. Other similar posts may repeat the same underlying report rather than provide independent corroboration. The 78 count is a term-overlap count and includes partial or unrelated matches; no primary source or operational record was fetched.

## Claim 2 — Reported casualties in Okhtyrka

**Claim (verbatim from sample line 24):**

> Через удар дронами армії Росії по Охтирці на Сумщині поранені 12 людей, серед них двоє дітей.

**Signals returned**

- `key_terms`: `через`, `удар`, `дронами`, `армії`, `росії`, `по`, `охтирці`, `сумщині`, `поранені`, `людей`, `серед`, `них`, `двоє`, `дітей`
- `entities_heuristic`: `Через`, `Росії`, `Охтирці`, `Сумщині`
- `numbers`: `12`; `dates`: `[]`
- `matched_record_count`: `717`; `evidence_coverage`: `context_only`; `data_status`: `available`

**Sample context**

- `aisberg_sample.jsonl:24`, 2025-08-20, СУСПІЛЬНЕ НОВИНИ: reports 12 injured, including two children.
- `aisberg_sample.jsonl:37`, 2025-08-20, Лачен пише: also reports 12 injured, including two children.
- `aisberg_sample.jsonl:92`, 2025-08-20, Україна Сейчас: reports 14 injured.
- `aisberg_sample.jsonl:98`, 2025-08-20, ТСН новини: reports 14 injured, including children.

**Result:** `verdict=unverified`, `confidence=null`.

**Limitations:** The sample contains different reported counts (12 and 14); this analysis does not determine why they differ or which report is correct. The high match count is lexical overlap, not 717 independent sources. `inconsistent_source_reports=false` does not resolve this discrepancy: that signal compares exact source-reported fact-check verdict labels, not conflicting figures across ordinary posts. No official incident record was fetched.

## Claim 3 — Reports attributed to Bloomberg

**Claim (verbatim from sample line 2):**

> 🪖⚡️**Близько 10 країн готові відправити війська до України в рамках мирної угоди, **— Bloomberg з посиланням на джерела

**Signals returned**

- `key_terms`: `близько`, `країн`, `готові`, `відправити`, `війська`, `україни`, `рамках`, `мирної`, `угоди`, `bloomberg`, `посиланням`, `джерела`
- `entities_heuristic`: `Близько`, `України`, `Bloomberg`
- `numbers`: `10`; `dates`: `[]`
- `matched_record_count`: `173`; `evidence_coverage`: `context_only`; `data_status`: `available`

**Sample context**

- `aisberg_sample.jsonl:2`, 2025-08-19, ТСН новини / ТСН.ua: attributes the “about 10 countries” report to Bloomberg and unnamed sources.
- `aisberg_sample.jsonl:124`, 2025-08-20, ТСН новини / ТСН.ua: repeats a similar report attributed to Bloomberg sources.

**Result:** `verdict=unverified`, `confidence=null`.

**Limitations:** The dataset contains posts attributing the report to Bloomberg; it does not establish that the plans were finalized or carried out. The original Bloomberg report and the cited sources were not retrieved or checked. The two excerpts are from the same channel, and matching posts may repeat one report. The 173 count is term overlap, not independent corroboration.

## Interpretation

All three outputs intentionally retain `unverified` with `confidence=null`. The adapter makes the local sample searchable; it does not authenticate posts, establish source independence, reconcile conflicting reports, or validate the underlying events. Treat the results as leads for follow-up against primary sources, not as factual conclusions.

**Attribution:** Aisberg Telegram News UA dataset, [CC BY 4.0](https://huggingface.co/datasets/aisbergpublicorganization/telegram-news-ua-dataset). Dataset contents are reproduced here only as brief contextual excerpts; retain attribution when reusing them.
