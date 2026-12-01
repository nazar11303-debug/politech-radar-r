# Telegram Political & News Content Analysis

**A reproducible R pipeline for quantitative analysis of public Ukrainian Telegram channel posts.**

[Українська версія нижче](#аналіз-політичного-та-новинного-контенту-в-telegram)

## Python MCP demo

See the [Aisberg disagreement case: 12 vs 14 injured in Okhtyrka](examples/demo_aisberg.md) for a reproducible analysis of conflicting reports in the local sample. The result remains `unverified`; follow the [Claude Desktop screenshot/GIF checklist](examples/mcp_external_setup.md) to capture the MCP call.

See the [data.gov.ua registry demo](examples/demo_registry_ua.md) for local CSV searches, and the [external MCP setup and capture checklist](examples/mcp_external_setup.md) for Claude Desktop, Cursor, and a screenshot/GIF walkthrough.

The six MCP tools are `verify_claim` (heuristic claim signals against repository records), `search_repository` (literal search in aggregate reports), `ingest_aisberg` (load an explicitly supplied Aisberg file or URL), `fetch_newsagent` (load a local response or call the optional documented API; requires `NEWSAGENT_API_KEY`), `search_registry` (search a supplied local export), and `inspect_media` (local file hash and metadata inspection). Without the NewsAgent key or a local response file, `fetch_newsagent` reports `not_configured`.

### Local Gradio demo

Install the optional Gradio and media extras, then start the interface from the repository directory:

```powershell
.\.venv\Scripts\python.exe -m pip install -e ".[dev,media,web]"
.\.venv\Scripts\python.exe -m web_demo
```

The browser opens at `http://127.0.0.1:7860`. The three tabs provide claim analysis (including the Okhtyrka `12 vs 14` preset), local registry search, and media inspection. If `data/aisberg_sample.jsonl` is absent, Aisberg reports `not_configured`; a supplied missing path reports `unavailable`. The interface binds to loopback, disables Gradio analytics, keeps sharing disabled, and uses no external data APIs. Verdicts stay `unverified`: this highlights context and possible discrepancies, not an automatic judge of truth. Stop with `Ctrl+C`.

To select a different local Aisberg file:

```powershell
.\.venv\Scripts\python.exe -m web_demo --aisberg-path .\data\aisberg_sample.jsonl
```

### MCP visual demo

After recording with the [screenshot/GIF checklist](examples/mcp_external_setup.md), place the capture in `examples/` and uncomment the matching image line below. No capture is checked in yet.

```text
GIF:        examples/mcp_demo.gif
Screenshot: examples/mcp_demo.png
```

<!-- Uncomment after adding the corresponding capture file:
![MCP server tool call and structured response](examples/mcp_demo.gif)
![MCP server tool call and structured response](examples/mcp_demo.png)
-->

### Windows MCP configuration

The Claude Desktop and Cursor stdio JSON formats document `command` and `args`, but not a `cwd` field. This bootstrap sets the repository as the server process working directory before starting the module:

```json
{
  "mcpServers": {
    "politech-radar-r": {
      "command": "C:\\Users\\Nazar\\Projects\\politech-radar-r\\.venv\\Scripts\\python.exe",
      "args": [
        "-c",
        "import os, runpy; os.chdir(r'C:\\Users\\Nazar\\Projects\\politech-radar-r'); runpy.run_module('mcp_server', run_name='__main__')"
      ]
    }
  }
}
```

## Project goal

This open project collects recent posts from public Telegram web previews and summarizes recurring terms and media/political narrative frames. It is designed as a transparent research and portfolio project, not as a source of automated fact-checking or political persuasion. Public posts can be incomplete, edited, or removed; validate findings against primary sources.

The starter channel list is `truexanewsua`, `uniannet`, `babel`, `suspilnenews`, and `znua_live`. The scraper reads up to five recent pages of the public `https://t.me/s/<channel>` preview; it does not use Telegram credentials or access private channels. Please respect Telegram's terms, robots/access policies, and reasonable request rates.

## Pipeline architecture

```text
Public Telegram previews
          |
          v
R data pipeline (scrape -> tokenize -> frame analysis -> plots)
          |
          +--> data/raw_posts.csv
          +--> output/narrative_report.csv
          +--> output/plots/*.png
                         |
                         v
              LLM Policy Brief (optional)
       e.g. upload the report CSV to Dust's
       "Політтехнолог-Фактчекер" agent
```

The report contains `report_type`, `date`, `channel`, `item`, and `count` fields. Report types include individual terms, bigrams, frame counts by channel, and frame counts by day. Use the CSV as structured input for an AI agent, and ask it to distinguish measured frequencies from interpretation and to cite primary sources.

## Visualizations

- **`top_terms.png`** — the 15 most frequent non-stopword terms across the collected posts.
- **`frames_by_channel.png`** — compares six keyword-based narrative frames across channels.
- **`mentions_timeline.png`** — daily post volume and the number of posts matching the selected frames.

All charts use a dark analytical theme and are saved at 300 dpi.

### Preview

![Top 15 terms in the information space](output/plots/top_terms.png)

![Narrative frames by channel](output/plots/frames_by_channel.png)

![Posting and topic intensity over time](output/plots/mentions_timeline.png)

## Requirements and run

- R 4.1 or later.
- Internet access for package installation and live Telegram previews. If no posts can be retrieved, the scraper writes a clearly labelled synthetic demonstration dataset instead.

From the project directory, run:

```sh
Rscript run_pipeline.R
```

The pipeline checks the required CRAN packages and installs missing ones from `https://cloud.r-project.org` into the user's R library; administrator privileges are not required. It then runs the three scripts in order.

To exercise the full pipeline without network requests, set the demo-mode environment variable:

```powershell
$env:TELEGRAM_DEMO_MODE = "1"
Rscript run_pipeline.R
```

Synthetic rows have `source = "demo"` and IDs prefixed with `demo-`. Live rows have `source = "telegram"`. Do not treat demo data as observed channel activity.

## Project structure

```text
scripts/
  01_scrape_telegram.R
  02_narrative_analysis.R
  03_visualize.R
data/
  raw_posts.csv                 # generated locally; not committed
output/
  narrative_report.csv          # generated
  plots/                        # generated PNGs
core/                           # claim signals, evidence coverage, and limitations
mcp_server/                     # local MCP tools (Python)
ingest/                         # normalized records and repository/Aisberg/NewsAgent adapters
registries/                     # local CSV/JSON/JSONL registry-export lookup
media_verify/                   # local hash, format, and optional EXIF inspection
web_demo/                       # optional Gradio local interface
tests/                          # Python tests
pyproject.toml                  # Python package and MCP SDK dependency
run_pipeline.R
```

## Limitations

Collection is limited to up to five recent public preview pages per channel at run time, not a complete archive. Keyword frames are intentionally inspectable heuristics; they can miss context, irony, negation, and ambiguous wording. The project performs no stance, truth, or author-intent classification.

The generated `data/raw_posts.csv` contains post text and is excluded from version control. Run the pipeline locally to create it; only aggregate analysis results and plots are tracked.

## Modular Python MCP tools

The package exposes six local MCP tools:

- `verify_claim` accepts a claim plus optional context, source references, and date. It returns `claim`, `verdict`, `confidence`, `evidence`, `limitations`, and `signals`. Signals include heuristic terms/entities/numbers/dates, record matches, evidence coverage, source-reported verdict inconsistencies, and a contextual numeric-discrepancy flag with matched record IDs and adjacent unit context. Equivalent numeric formats are normalized; incompatible units are not compared. The flag is a heuristic lead, not a truth verdict. A mention or an imported verdict never becomes independent confirmation: verdict stays `unverified`, confidence is `null`, and caller-provided source references are `not_checked`.
- `search_repository` searches literal word overlap in CSV summaries under `output/`. Matches are marked `aggregate_context_only`; counts and keyword-frame labels are not evidence that a claim is true. The ignored `data/raw_posts.csv` is never read.
- `ingest_aisberg` reads an explicitly supplied Aisberg monthly JSONL snapshot or per-cluster JSON file, or fetches a directly supplied HTTP(S) URL. It does not download the dataset by default and enforces a record limit.
- `fetch_newsagent` reads a local JSON/JSONL response file or requests the documented NewsAgent Data `/v1/feed` endpoint when `NEWSAGENT_API_KEY` is configured. The key is sent only to the documented HTTPS host; query parameters are restricted to those in its published API documentation. Provider scores and labels are imported data, not independently verified conclusions.
- `search_registry` searches only a caller-supplied local CSV/JSON/JSONL file or directory. Without a path it returns `not_configured`; matches remain `unverified`, and `no_match` applies only to the supplied export.
- `inspect_media` inspects a caller-supplied local file, returning its SHA-256, size, detected format, and optional image metadata. A missing file returns `unavailable`; without Pillow EXIF is `not_checked`. File measurements never certify authenticity.

The R pipeline remains the data-generation and analysis layer. `ingest/repository.py` adapts its aggregate CSV output into normalized records; the adapter only reads CSV files under `output/`, never files in `data/` or ignored raw inputs. Aisberg monthly records and cluster fact-check reports are supported using the dataset's published schemas. Aisberg data is CC BY 4.0; attribute the dataset if reusing it. The NewsAgent endpoint and `X-API-Key` authentication follow the provider's docs. These external adapters preserve source and status, but do not validate upstream claims or evidence.

`registries/` provides `LocalRegistryAdapter` for an explicitly supplied CSV, JSON, or JSONL file or a directory of those exports. Use `RegistryFieldMap` when the export uses non-standard column names. A matching row returns `unverified`; a complete search with no match returns `no_match`; missing configuration and incomplete exports are reported separately. No remote registry API is assumed or configured.

`media_verify/` provides `inspect_media` and `LocalMediaVerifier` for local files. They calculate SHA-256 and size, detect common image/audio/video signatures, and compare the detected format with the filename extension. Image EXIF inspection uses the optional Pillow dependency; without it, metadata status is `not_checked`, not “no EXIF”. A missing EXIF block is only reported after successful inspection. All results keep `authenticity_status: unverified`: hashes and metadata do not prove source, editing history, or authenticity. Video/audio container metadata and forensic tamper analysis are not implemented.

### Install and run

Python 3.11+ and the official MCP Python SDK v2 are required. From the repository directory:

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -e ".[dev]"
.\.venv\Scripts\python.exe -m mcp_server
```

For image EXIF inspection, install the optional media dependency:

```powershell
.\.venv\Scripts\python.exe -m pip install -e ".[media]"
```

The server uses MCP stdio transport by default. Keep the server process under the MCP host; do not run the command in a terminal and expect it to print a response.

For a copyable Windows MCP configuration, see [the quick-start entry above](#windows-mcp-configuration).

Run the unit tests and the MCP stdio subprocess integration test with:

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests
.\.venv\Scripts\python.exe -m pytest
```

For the optional NewsAgent API tool, configure `NEWSAGENT_API_KEY` in the MCP host's environment for this server. Do not commit the key. Without a local response path or configured key, `fetch_newsagent` reports `not_configured`. `ingest_aisberg` similarly reports `not_configured` unless a local file or direct URL is supplied. The external adapters can also be used directly from Python:

```python
from ingest.aisberg import AisbergDatasetAdapter
from ingest.newsagent import NewsAgentAdapter

aisberg = AisbergDatasetAdapter(path="data/08_2026.jsonl", max_records=500).load()
news = NewsAgentAdapter(
    api_key=None,  # pass a locally configured key to make an API request
    path="response.json",
).load()
```

Official source documentation:

- [Aisberg dataset card and schemas](https://huggingface.co/datasets/aisbergpublicorganization/telegram-news-ua-dataset) · [dataset downloads and licence](https://aisberg.live/data/)
- [NewsAgent Data API documentation](https://newsagentdata.com/documentation/)

### Модульні інструменти Python MCP

Доступні шість локальних інструментів MCP:

- `verify_claim` приймає твердження та необов'язкові контекст, посилання на джерела й дату. Результат містить `claim`, `verdict`, `confidence`, `evidence`, `limitations` і `signals`. Сигнали включають евристичні терми/сутності/числа/дати, збіги записів, наявність контексту, розбіжність вердиктів джерел і прапорець числової розбіжності з ID записів та одиницями біля числа. Еквівалентні числові формати нормалізуються, а несумісні одиниці не порівнюються. Це евристична підказка для перевірки, а не вердикт істинності. Згадка чи імпортований вердикт не стають незалежним підтвердженням: вердикт лишається `unverified`, впевненість — `null`, надані посилання позначаються `not_checked`.
- `search_repository` шукає буквальні збіги слів у CSV-звітах із `output/`. Збіги мають статус `aggregate_context_only`; частоти та фрейми не доводять істинність твердження. Ігнорований файл `data/raw_posts.csv` не читається.
- `ingest_aisberg` читає явно переданий місячний JSONL-файл або JSON-звіт кластера Aisberg чи завантажує прямо переданий HTTP(S) URL. Автоматичного завантаження датасету немає; діє обмеження кількості записів.
- `fetch_newsagent` читає локальну JSON/JSONL-відповідь або викликає документований endpoint NewsAgent Data `/v1/feed`, якщо налаштовано `NEWSAGENT_API_KEY`. Ключ передається лише документованому HTTPS-хосту; параметри обмежені опублікованою документацією API. Оцінки й мітки провайдера не є незалежно перевіреними висновками.
- `search_registry` шукає лише в явно переданому локальному CSV/JSON/JSONL-файлі або каталозі. Без шляху повертає `not_configured`; збіги мають статус `unverified`, а `no_match` стосується лише переданої вигрузки.
- `inspect_media` перевіряє явно переданий локальний файл і повертає SHA-256, розмір, визначений формат і доступні метадані зображення. Відсутній файл повертає `unavailable`; без Pillow EXIF має статус `not_checked`. Вимірювання файлу не підтверджують його автентичність.

R-конвеєр залишається шаром збору й аналізу. `ingest/repository.py` перетворює агреговані CSV-звіти на нормалізовані записи та читає лише CSV з `output/`, не звертаючись до `data/` чи ігнорованих сирих файлів. Місячні записи й звіти фактчекінгу Aisberg читаються за опублікованими схемами. Ліцензія Aisberg — CC BY 4.0; при повторному використанні потрібна атрибуція. Endpoint і заголовок `X-API-Key` NewsAgent узяті з документації провайдера. Адаптери зберігають джерело та статус, але не перевіряють твердження чи докази першоджерел.

`registries/` містить `LocalRegistryAdapter` для явно переданих CSV-, JSON- і JSONL-файлів або каталогу з такими вигрузками. Якщо назви колонок відрізняються, передайте `RegistryFieldMap`. Знайдений запис має статус `unverified`; завершений пошук без збігів — `no_match`; відсутня конфігурація та неповна вигрузка мають окремі статуси. Віддалені API реєстрів не припускаються й не налаштовані.

`media_verify/` надає `inspect_media` і `LocalMediaVerifier` для локальних файлів: SHA-256, розмір, пошук підписів поширених форматів зображень/аудіо/відео та порівняння формату з розширенням. EXIF-метадані зображень читаються через необов'язкову бібліотеку Pillow; без неї статус EXIF — `not_checked`, а не «відсутній». Відсутність EXIF вказується лише після успішної перевірки. `authenticity_status` завжди `unverified`: хеш і метадані не підтверджують джерело, історію редагувань чи автентичність. Метадані відео/аудіо та криміналістичний аналіз монтажу не реалізовані.

### Локальне Gradio-демо

Встановіть необов'язкові залежності Gradio та медіаінспекції й запустіть інтерфейс із кореня репозиторію:

```powershell
.\.venv\Scripts\python.exe -m pip install -e ".[dev,media,web]"
.\.venv\Scripts\python.exe -m web_demo
```

Браузер відкриється за адресою `http://127.0.0.1:7860`. Три вкладки надають аналіз тверджень (зокрема пресет Охтирки `12 vs 14`), локальний пошук у реєстрі та інспекцію медіа. Якщо `data/aisberg_sample.jsonl` відсутній, Aisberg повертає `not_configured`; для переданого відсутнього шляху — `unavailable`. Інтерфейс доступний лише на loopback, аналітика Gradio та спільний доступ вимкнені, зовнішні API джерел не викликаються. Вердикти лишаються `unverified`: інтерфейс підсвічує контекст і можливі розбіжності, а не автоматично визначає істину. Зупиніть через `Ctrl+C`.

Для виклику API NewsAgent задайте `NEWSAGENT_API_KEY` у середовищі MCP-хоста для цього сервера. Не додавайте ключ до Git. Без локального файлу або ключа `fetch_newsagent` повертає `not_configured`. `ingest_aisberg` так само повертає цей статус без шляху чи URL. Джерела документації: [схеми Aisberg](https://huggingface.co/datasets/aisbergpublicorganization/telegram-news-ua-dataset), [завантаження й ліцензія Aisberg](https://aisberg.live/data/), [API NewsAgent](https://newsagentdata.com/documentation/).

Для перевірки EXIF встановіть додаткову залежність: `.\.venv\Scripts\python.exe -m pip install -e ".[media]"`.

---

# Аналіз політичного та новинного контенту в Telegram

**Відтворюваний конвеєр на R для кількісного аналізу дописів із публічних українських Telegram-каналів.**

## Мета проєкту

Проєкт збирає доступні дописи з публічних веб-стрічок Telegram і підсумовує частотність термінів та медійних/політичних наративних фреймів. Це прозорий дослідницький і портфоліо-проєкт, а не інструмент автоматичної перевірки фактів чи політичного переконання. Публічні дописи можуть бути неповними, відредагованими або видаленими — висновки слід перевіряти за першоджерелами.

Початковий список каналів: `truexanewsua`, `uniannet`, `babel`, `suspilnenews`, `znua_live`. Парсер читає до п'яти останніх сторінок публічної стрічки `https://t.me/s/<channel>` і не використовує облікові дані Telegram чи приватні канали. Дотримуйтеся правил Telegram та помірної частоти запитів.

## Архітектура конвеєра

```text
Публічні стрічки Telegram
          |
          v
Конвеєр даних R (збір -> токенізація -> фрейми -> графіки)
          |
          +--> data/raw_posts.csv
          +--> output/narrative_report.csv
          +--> output/plots/*.png
                         |
                         v
          LLM Policy Brief (опційно)
       CSV можна завантажити в Dust-агента
          «Політтехнолог-Фактчекер»
```

Звіт містить поля `report_type`, `date`, `channel`, `item`, `count`: терми, біграми, частотність фреймів за каналами та днями. Під час передавання CSV AI-агенту варто просити його відрізняти виміряні частоти від інтерпретацій і наводити першоджерела.

## Графіки

- **`top_terms.png`** — 15 найчастотніших термів після вилучення стоп-слів.
- **`frames_by_channel.png`** — порівняння шести фреймів, визначених за ключовими словами, між каналами.
- **`mentions_timeline.png`** — кількість дописів і згадок вибраних фреймів за днями.

Графіки мають темне аналітичне оформлення та роздільність 300 dpi.

### Попередній перегляд

![15 найчастотніших термів в інформаційному просторі](output/plots/top_terms.png)

![Наративні фрейми за каналами](output/plots/frames_by_channel.png)

![Динаміка публікацій і тем](output/plots/mentions_timeline.png)

## Вимоги та запуск

- R 4.1 або новіший.
- Доступ до інтернету потрібен для встановлення пакетів і читання актуальних стрічок. Якщо отримати дописи не вдасться, парсер збереже чітко позначений синтетичний демонстраційний датасет.

У каталозі проєкту виконайте:

```sh
Rscript run_pipeline.R
```

Скрипт перевіряє потрібні CRAN-пакети та встановлює відсутні з `https://cloud.r-project.org` у бібліотеку користувача (права адміністратора не потрібні), після чого послідовно запускає три етапи.

Для перевірки без мережевих запитів увімкніть демо-режим:

```powershell
$env:TELEGRAM_DEMO_MODE = "1"
Rscript run_pipeline.R
```

У синтетичних рядках `source = "demo"`, а ID починаються з `demo-`; у зібраних дописах `source = "telegram"`. Не трактуйте демонстраційні дані як реальну активність каналів.

## Обмеження

Збір обмежений п'ятьма останніми сторінками публічної веб-стрічки на момент запуску й не є повним архівом. Фрейми визначаються прозорими евристиками за ключовими словами: вони можуть не врахувати контекст, іронію, заперечення або неоднозначні формулювання. Проєкт не визначає позицію, правдивість чи наміри авторів.

Згенерований `data/raw_posts.csv` містить тексти дописів і не додається до системи контролю версій. Запустіть конвеєр локально, щоб створити цей файл; до репозиторію потрапляють лише агрегований звіт і графіки.
