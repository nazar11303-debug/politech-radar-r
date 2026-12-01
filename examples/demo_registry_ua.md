# Local registry search: data.gov.ua sample

This demo proves that `search_registry` reads a real local CSV export. A row match only identifies text in this sample; it does not verify legal identity, current registration, or official status.

## Source and local sample

- Dataset: [Єдиний реєстр об'єктів державної власності](https://data.gov.ua/dataset/d21bd318-7c2b-493f-ba5b-c302e42110f8), dataset ID `d21bd318-7c2b-493f-ba5b-c302e42110f8` (the portal API's dataset `name` is `af86e5d3-0176-440d-bda4-d537077c0635`).
- Resource: [Perelik_SG_01_07_2025_n](https://data.gov.ua/dataset/d21bd318-7c2b-493f-ba5b-c302e42110f8/resource/2485ae8c-4d54-46eb-a25b-ee6fecda437c), resource ID `2485ae8c-4d54-46eb-a25b-ee6fecda437c`. Its metadata description dates the list of state-sector business entities to 2025-07-01; the resource metadata reports an update on 2025-09-22.
- Direct CSV URL: `https://data.gov.ua/dataset/d21bd318-7c2b-493f-ba5b-c302e42110f8/resource/2485ae8c-4d54-46eb-a25b-ee6fecda437c/download/perelik_sg_01_07_2025_n.csv`.
- License metadata: `license_id=cc-by`, `license_title=Creative Commons Attribution`; the dataset metadata does not specify a version. The portal's [open-data terms](https://data.gov.ua/pages/aboutuser2) require attribution to the source.
- Local file: `data/data_gov_enterprises_sample.csv`, containing the first **148 complete data rows** (149 CSV lines including the header). The portal CSV response available in this environment ended part-way through row 149; a direct shell request returned HTTP 403, so this is deliberately a small excerpt, not the complete resource. `data/` is ignored by Git.
- Local sample size: 33,486 bytes; SHA-256 `4d122247ed2d0444db34b7036f89362969359845662898fe911ef959bb9c5305`.

The CSV columns, as present in the downloaded resource, are:

1. `№ з/п`
2. `Повне найменування`
3. `Код суб'єкта управління`
4. `Назва суб'єкта управління`
5. `Організаційна форма cуб'єкта господарювання (зокрема державні підприємства - ДП, господарські товариства з КПД >50% - ГТ)`

## Field mapping

The canonical name and entity-type fields are mapped to the CSV's actual headers:

```python
field_map = {
    "name": "Повне найменування",
    "entity_type": (
        "Організаційна форма cуб'єкта господарювання "
        "(зокрема державні підприємства - ДП, господарські товариства з КПД >50% - ГТ)"
    ),
}
```

There is no company registration code or registry-status column in this CSV. Therefore `identifier` and `registry_status` are intentionally left unmapped (and return `null`); `№ з/п` is only a row number, and `Код суб'єкта управління` identifies the managing body, not the listed enterprise. The adapter's `source` value is the local filename; the portal URL is recorded above as provenance.

## Start the server and call the MCP tool

For Claude Desktop or Cursor, use the working-directory-safe configuration in [the external MCP setup guide](mcp_external_setup.md). To start manually from the repository root:

```powershell
.\.venv\Scripts\python.exe -m mcp_server
```

The stdio server is normally launched by the MCP host. In chat, ask the host to call `search_registry` with this argument shape (use the actual absolute path to this checkout):

```json
{
  "query": "ДЕРЖАВНЕ ПІДПРИЄМСТВО \"АРХІТЕКТУРНО-БУДІВЕЛЬНИЙ ІНЖИНІРИНГ\"",
  "path": "C:\\Users\\Nazar\\Projects\\politech-radar-r\\data\\data_gov_enterprises_sample.csv",
  "field_map": {
    "name": "Повне найменування",
    "entity_type": "Організаційна форма cуб'єкта господарювання (зокрема державні підприємства - ДП, господарські товариства з КПД >50% - ГТ)"
  }
}
```

## Live query results

These are results from actual MCP `search_registry` calls against the local 148-row extract. For a match, the tool reports `status=unverified` and a `match_count`; “match” is not a truth verdict.

| Query | Result | What it establishes |
|---|---|---|
| `ДЕРЖАВНЕ ПІДПРИЄМСТВО "АРХІТЕКТУРНО-БУДІВЕЛЬНИЙ ІНЖИНІРИНГ"` | `status=unverified`, `source_status=available`, `match_count=1` | Exact row text exists in this local sample; returned `entity_type` is `ДП`. |
| `СЛУЖБА МІСЦЕВИХ АВТОМОБІЛЬНИХ ДОРІГ` | `status=unverified`, `source_status=available`, `match_count=5` | Partial text appears in five rows, including the Vinnytsia and Volyn oblast entries. |
| `Укрзалізниця` | `status=no_match`, `source_status=available`, `match_count=0` | No literal match in these 148 rows only. This says nothing about the complete portal resource or any current register. |

`search_registry` searches supplied local files, not data.gov.ua live. A matching row is not independently checked against the source portal or another authority. The listed snapshot is dated 2025; it may be stale or incomplete, and repeated or similar names do not prove that an entity is currently registered. `no_match` is scoped to the supplied extract and must not be interpreted as proof of non-existence.
