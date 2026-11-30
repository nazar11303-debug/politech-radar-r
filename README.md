# Telegram Political & News Content Analysis

**A reproducible R pipeline for quantitative analysis of public Ukrainian Telegram channel posts.**

[Українська версія нижче](#аналіз-політичного-та-новинного-контенту-в-telegram)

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
run_pipeline.R
```

## Limitations

Collection is limited to up to five recent public preview pages per channel at run time, not a complete archive. Keyword frames are intentionally inspectable heuristics; they can miss context, irony, negation, and ambiguous wording. The project performs no stance, truth, or author-intent classification.

The generated `data/raw_posts.csv` contains post text and is excluded from version control. Run the pipeline locally to create it; only aggregate analysis results and plots are tracked.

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
