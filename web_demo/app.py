"""Lightweight Gradio interface over the existing local analysis modules."""

from __future__ import annotations

import argparse
import html
import os
import re
from pathlib import Path
from typing import Any

import gradio as gr

from core.claims import verify_claim
from ingest.aisberg import AisbergDatasetAdapter
from media_verify.local import inspect_media
from registries.local import LocalRegistryAdapter


REPOSITORY_ROOT = Path(__file__).resolve().parents[1]
DEFAULT_AISBERG_PATH = REPOSITORY_ROOT / "data" / "aisberg_sample.jsonl"
PRESET_CLAIM = (
    "Через удар дронами армії Росії по Охтирці на Сумщині поранені 12 людей, "
    "серед них двоє дітей."
)
WEB_MAX_RECORDS = 10_000
MARKDOWN_SPECIAL_CHARS = re.compile(r"([\\`*_{}\[\]()#+.!|><~])")
STATUS_LABELS = {
    "available": "доступне (`available`)",
    "partial": "часткове (`partial`)",
    "not_configured": "не налаштоване (`not_configured`)",
    "unavailable": "недоступне (`unavailable`)",
    "unverified": "потребує незалежної перевірки (`unverified`)",
    "no_match": "збігів не знайдено (`no_match`)",
    "not_checked": "не перевірено (`not_checked`)",
    "invalid_input": "потрібне уточнення (`invalid_input`)",
}
HTML_DATA_STATUS_LABELS = {
    "available": "доступне",
    "partial": "частково доступне",
    "not_configured": "не налаштоване",
    "unavailable": "недоступне",
}
REPORT_STYLES = """
<style>
.radar-report{display:grid;gap:1rem;color:var(--body-text-color,#1f2937)}
.radar-status-card,.radar-quote-card{border:1px solid var(--border-color-primary,#d1d5db);
border-radius:14px;background:var(--background-fill-secondary,#fff);padding:1rem 1.15rem}
.radar-status-head{display:flex;align-items:center;gap:.55rem;flex-wrap:wrap}
.radar-status-pill{font-weight:700;color:#9a3412;background:rgba(249,115,22,.14);
border-radius:999px;padding:.3rem .7rem}
.radar-status-card p{margin:.65rem 0 0}
.radar-conflict-card{border:1px solid #f59e0b;border-left:5px solid #f59e0b;
border-radius:14px;background:rgba(245,158,11,.10);padding:1rem 1.15rem}
.radar-conflict-title{font-weight:700;font-size:1.05rem}
.radar-values{display:flex;align-items:baseline;gap:.7rem;flex-wrap:wrap;
font-size:clamp(1.4rem,3vw,2rem);font-weight:750;margin:.7rem 0}
.radar-vs{font-size:.9rem;font-weight:600;opacity:.7}
.radar-channels{margin:.35rem 0 0}
.radar-section-title{margin:.25rem 0 0}
.radar-source-note{opacity:.72;margin:-.6rem 0 0}
.radar-evidence-grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(280px,1fr));gap:.8rem}
.radar-quote-card{display:flex;flex-direction:column;gap:.65rem}
.radar-quote-meta{display:grid;gap:.2rem}
.radar-channel{font-weight:700}
.radar-date{font-size:.9rem;opacity:.72}
.radar-quote{border-left:3px solid var(--border-color-primary,#9ca3af);margin:0;
padding:.1rem 0 .1rem .8rem;line-height:1.55}
.radar-warning{border-radius:10px;background:rgba(148,163,184,.12);padding:.75rem 1rem;
margin:0;font-size:.92rem}
.radar-empty{border:1px dashed var(--border-color-primary,#9ca3af);border-radius:12px;
padding:1rem;opacity:.8}
</style>
"""


def _optional_path(value: str | Path | None) -> str | Path | None:
    if value is None:
        return None
    text = str(value).strip()
    return text or None


def analyze_claim(
    claim: str,
    aisberg_path: str | Path | None = None,
) -> dict[str, Any]:
    """Run the core analysis over only the explicitly supplied local Aisberg data."""
    dataset = AisbergDatasetAdapter(
        path=_optional_path(aisberg_path),
        max_records=WEB_MAX_RECORDS,
    ).load()
    if not claim.strip():
        return {
            "error": "Введіть непорожній текст твердження.",
            "dataset_status": dataset.status,
            "dataset_records_loaded": len(dataset.records),
            "source_limitations": dataset.limitations,
            "signals": {},
            "evidence": [],
            "numeric_discrepancies": [],
            "limitations": ["Твердження не було проаналізовано."],
        }

    result = verify_claim(
        claim,
        records=dataset.records,
        data_status=dataset.status,
    )
    return {
        **result,
        "dataset_status": dataset.status,
        "dataset_records_loaded": len(dataset.records),
        "source_limitations": dataset.limitations,
        "numeric_discrepancies": result["signals"]["numeric_discrepancies"],
    }


def claim_outputs(
    claim: str,
    aisberg_path: str | Path | None = None,
) -> tuple[str, str, dict[str, Any]]:
    """Render visual report cards and keep details in collapsed panels."""
    report = analyze_claim(claim, aisberg_path)
    return (
        _claim_report_html(report),
        _claim_limitations_markdown(report),
        _claim_technical_data(report),
    )


def _status_label(status: str | None) -> str:
    if status is None:
        return "невідомий статус"
    return STATUS_LABELS.get(status, f"`{_markdown_text(status)}`")


def _markdown_text(value: Any) -> str:
    """Escape source-controlled text before placing it in Markdown."""
    escaped = html.escape(str(value), quote=False)
    return MARKDOWN_SPECIAL_CHARS.sub(r"\\\1", escaped)


def _markdown_code(value: Any) -> str:
    escaped = html.escape(str(value), quote=False).replace("`", "&#96;")
    return f"`{escaped}`"


def _html_text(value: Any) -> str:
    return html.escape(str(value), quote=True)


def _compact_record_id(record_id: Any) -> str:
    value = str(record_id or "не вказано")
    prefix, separator, suffix = value.partition(":")
    if separator and prefix.casefold().endswith((".jsonl", ".json")):
        return suffix
    return value


def _channel_for_record(record: dict[str, Any]) -> str:
    metadata = record.get("metadata")
    if isinstance(metadata, dict):
        channel = metadata.get("channel")
        if isinstance(channel, str) and channel.strip():
            return channel.strip()
    return str(record.get("source") or "Канал не вказано")


def _prioritized_evidence(report: dict[str, Any], limit: int = 6) -> list[dict[str, Any]]:
    evidence = [
        item
        for item in report.get("evidence", [])
        if isinstance(item, dict) and item.get("text_excerpt")
    ]
    by_id = {
        item.get("record_id"): item
        for item in evidence
        if item.get("record_id") is not None
    }
    selected: list[dict[str, Any]] = []
    for discrepancy in report.get("numeric_discrepancies", []):
        for record_id in discrepancy.get("record_ids", []):
            if record_id is None:
                continue
            item = by_id.get(record_id)
            if item is not None and item not in selected:
                selected.append(item)
    if selected:
        return selected[:limit]
    for item in evidence:
        selected.append(item)
    return selected[:limit]


def _excerpt_for_record(
    record: dict[str, Any],
    report: dict[str, Any],
) -> str:
    text = _clean_source_text(record.get("text_excerpt", ""))
    target_number = None
    for discrepancy in report.get("numeric_discrepancies", []):
        for record_id, value in zip(
            discrepancy.get("record_ids", []),
            discrepancy.get("values", []),
        ):
            if record_id == record.get("record_id"):
                target_number = str(value)
                break
        if target_number is not None:
            break

    excerpt = text
    sentences = [
        sentence.strip()
        for sentence in re.split(r"(?<=[.!?])\s+|\n+", text)
        if sentence.strip()
    ]
    if target_number is not None:
        matching_sentence = next(
            (
                sentence
                for sentence in sentences
                if re.search(
                    rf"(?<!\d){re.escape(target_number)}(?!\d)",
                    sentence,
                )
            ),
            None,
        )
        if matching_sentence is not None:
            excerpt = matching_sentence
    else:
        terms = [
            str(term).casefold()
            for term in record.get("matched_terms", [])
            if isinstance(term, str) and len(term) >= 4
        ]
        best_sentence = max(
            sentences,
            key=lambda sentence: sum(
                term in sentence.casefold() for term in terms
            ),
            default=None,
        )
        if best_sentence is not None:
            excerpt = best_sentence

    if len(excerpt) > 280:
        excerpt = excerpt[:277].rstrip() + "…"
    if excerpt != text and not excerpt.endswith(("…", "...")):
        excerpt = excerpt.rstrip() + "…"
    return excerpt


def _clean_source_text(value: Any) -> str:
    text = str(value).replace("\r\n", "\n").replace("\r", "\n")
    text = re.sub(
        r"\[([^\]]+)\]\s*\(\s*\[url\]\s*\)",
        r"\1",
        text,
        flags=re.IGNORECASE,
    )
    text = re.sub(
        r"\[([^\]]+)\]\s*\(\s*\[url\]\s*",
        r"\1 ",
        text,
        flags=re.IGNORECASE,
    )
    text = re.sub(
        r"\[([^\]]+)\]\(\s*https?://[^)\s]*\)",
        r"\1",
        text,
        flags=re.IGNORECASE,
    )
    text = re.sub(r"\[url\]", "", text, flags=re.IGNORECASE)
    text = re.sub(r"(?<!\\)(?:\*\*|__|\*|_)", "", text)
    return text


def _format_discrepancy_values(discrepancy: dict[str, Any]) -> list[str]:
    values = discrepancy.get("values", [])
    units = discrepancy.get("units", [])
    formatted_values = []
    for index, value in enumerate(values):
        unit = units[index] if index < len(units) else None
        if unit == "percent":
            unit = "відсотків"
        suffix = f" {unit}" if unit else ""
        formatted_values.append(_html_text(f"{value}{suffix}"))
    return formatted_values


def _claim_report_html(report: dict[str, Any]) -> str:
    signals = report["signals"]
    record_count = report.get("dataset_records_loaded", 0)
    source_status = report.get("dataset_status", "not_configured")
    if report.get("error"):
        status_html = (
            '<section class="radar-status-card">'
            '<div class="radar-status-head">'
            '<span class="radar-status-pill">Потрібне уточнення</span>'
            f"<code>{_html_text(source_status)}</code></div>"
            f"<p>{_html_text(report['error'])}</p></section>"
        )
    else:
        data_status = HTML_DATA_STATUS_LABELS.get(source_status, "невідоме")
        formatted_record_count = f"{record_count:,}".replace(",", " ")
        status_html = (
            '<section class="radar-status-card">'
            '<h2 class="radar-section-title">Підсумок перевірки</h2>'
            '<div class="radar-status-head">'
            '<span class="radar-status-pill">Не підтверджено</span>'
            '<code>unverified</code></div>'
            f"<p><strong>Оброблено записів:</strong> "
            f"{_html_text(formatted_record_count)}</p>"
            f"<p><strong>Статус джерела:</strong> {_html_text(data_status)} "
            f"(<code>{_html_text(source_status)}</code>)</p>"
            '<p class="radar-date">Рівень упевненості не оцінювався.</p>'
            "</section>"
        )

    cards = _prioritized_evidence(report)
    evidence_cards = []
    for record in cards:
        timestamp = record.get("timestamp")
        record_date = (
            str(timestamp)[:10]
            if isinstance(timestamp, str) and timestamp
            else "не вказано"
        )
        excerpt = _excerpt_for_record(record, report)
        evidence_cards.append(
            '<article class="radar-quote-card">'
            '<div class="radar-quote-meta">'
            f'<span class="radar-channel">{_html_text(_channel_for_record(record))}</span>'
            f'<span class="radar-date">{_html_text(record_date)} · запис №'
            f' {_html_text(_compact_record_id(record.get("record_id")))}</span>'
            "</div>"
            f'<blockquote class="radar-quote">{_html_text(excerpt)}</blockquote>'
            "</article>"
        )

    discrepancies = report.get("numeric_discrepancies", [])
    if report.get("error"):
        conflict_html = (
            '<div class="radar-empty">Введіть твердження, щоб показати '
            "можливі розбіжності.</div>"
        )
        warning = "Обмеження: твердження не було проаналізовано."
    elif signals.get("contradiction_detected") and discrepancies:
        conflict_cards = []
        for discrepancy in discrepancies:
            values = _format_discrepancy_values(discrepancy)
            channels = [
                _html_text(channel)
                for channel in discrepancy.get("channels", [])
                if isinstance(channel, str) and channel.strip()
            ]
            values_html = (
                ' <span class="radar-vs">vs</span> '.join(
                    f"<span>{value}</span>" for value in values
                )
                if values
                else "Значення не вказані"
            )
            channels_html = " · ".join(channels) or "Канали не вказані"
            conflict_cards.append(
                '<section class="radar-conflict-card">'
                '<div class="radar-conflict-title">⚠️ Виявлено розбіжність у цифрах</div>'
                f'<div class="radar-values">{values_html}</div>'
                f'<p class="radar-channels"><strong>Канали:</strong> {channels_html}</p>'
                "</section>"
            )
        conflict_html = "".join(conflict_cards)
        warning = (
            "Обмеження: ці дописи не доводять, що описують ту саму подію, "
            "і не визначають, яка цифра правильна; статус — unverified."
        )
    elif signals.get("contradiction_detected"):
        conflict_html = (
            '<section class="radar-conflict-card">'
            '<div class="radar-conflict-title">⚠️ Виявлено сигнал розбіжності</div>'
            "<p>Докладні значення див. у технічних даних.</p></section>"
        )
        warning = (
            "Обмеження: збіги дають лише контекст і не підтверджують факт; "
            "статус — unverified."
        )
    elif source_status not in {"available", "partial"}:
        conflict_html = (
            '<div class="radar-empty">Немає доступного локального корпусу '
            "для пошуку розбіжностей.</div>"
        )
        warning = (
            "Обмеження: джерело не налаштоване або недоступне; статус — "
            "unverified."
        )
    else:
        conflict_html = (
            '<div class="radar-empty">У завантаженому зрізі числової '
            "розбіжності не виявлено.</div>"
        )
        warning = (
            "Обмеження: збіги дають лише контекст і не підтверджують або "
            "спростовують твердження; статус — unverified."
        )

    evidence_html = (
        "".join(evidence_cards)
        if evidence_cards
        else '<div class="radar-empty">У цьому локальному зрізі відповідних '
        "уривків не знайдено.</div>"
    )
    source_note = (
        '<p class="radar-source-note">Локальний зріз Aisberg</p>'
        if source_status in {"available", "partial"}
        else '<p class="radar-source-note">Локальний зріз не завантажено.</p>'
    )
    return (
        REPORT_STYLES
        + '<section class="radar-report">'
        + status_html
        + conflict_html
        + '<h2 class="radar-section-title">Знайдені уривки</h2>'
        + source_note
        + f'<div class="radar-evidence-grid">{evidence_html}</div>'
        + f'<p class="radar-warning">{_html_text(warning)}</p>'
        + "</section>"
    )


def translate_claim_limitation(item: str) -> str:
    if item.startswith("Term overlap, capitalized spans"):
        return "Зіставлення слів, чисел і дат є евристичним, а не семантичним аналізом."
    if item.startswith("No supplied source reference was fetched"):
        return "Надані посилання на джерела не завантажувалися й не автентифікувалися."
    if item.startswith("No claim has been independently confirmed"):
        return "Твердження не підтверджувалося й не спростовувалося незалежно; вердикт unverified, упевненість не оцінюється."
    if item.startswith("Matched posts and report rows provide context only"):
        return "Збіги в дописах і звітах дають лише контекст; частота згадок не доводить істинність."
    if item.startswith("No matching records were found"):
        return "У наданому корпусі збігів не знайдено; це не доводить, що твердження хибне."
    if item.startswith("Different normalized numbers appear"):
        return "Різні числа зі схожим контекстом — сигнал можливої розбіжності, а не доказ однієї події чи правильності будь-якого значення."
    if item.startswith("The source record reports an evidence chain"):
        return "У записі згадується ланцюжок доказів, але інструмент не отримував і не оцінював ці джерела."
    if item.startswith("Source-reported verdict labels differ"):
        return "Мітки вердиктів у джерелах для точного збігу різняться; це сигнал неузгодженості даних, а не розв'язання факту."
    if item.endswith("supplied record(s) are marked incomplete or unavailable."):
        count = item.split(" ", 1)[0]
        return f"{count} переданих записів позначені як неповні або недоступні."
    if item.startswith("Supplied context was recorded"):
        return "Переданий контекст збережено, але незалежно не перевірено."
    if item.startswith("The supplied date is context only"):
        return "Передана дата є лише контекстом і не перевірялася."
    if item.startswith("Data status:"):
        return f"Статус джерела: {item.partition(':')[2].strip()}"
    if item.startswith("Aisberg records are de-identified research data"):
        return "Зріз Aisberg знеособлений; при повторному використанні слід зазначати джерело та ліцензію CC BY 4.0."
    if item.startswith("Text and source metadata are contextual"):
        return "Текст і метадані джерела дають контекст; адаптер не перевіряє твердження."
    if item.startswith("Provide a local path or a direct JSONL/JSON URL"):
        return "Локальний файл Aisberg не налаштований."
    if item.startswith("Local dataset file does not exist"):
        return "Вказаний локальний файл Aisberg недоступний."
    if item.startswith("Local dataset file could not be read"):
        return "Не вдалося прочитати локальний файл Aisberg."
    if item.startswith("The supplied source is not a valid HTTP(S) URL"):
        return "Вказане джерело не є коректною HTTP(S)-адресою."
    if item.startswith("HTTP source returned status"):
        return "HTTP-джерело повернуло помилку; перегляньте технічний статус."
    if item.startswith("HTTP source could not be read"):
        return "Не вдалося прочитати HTTP-джерело."
    if item.startswith("Unsupported or invalid cluster JSON"):
        return "JSON-файл кластера має непідтримуваний або некоректний формат."
    if item.startswith("Aisberg-reported verdict and evidence are imported"):
        return "Вердикт і докази, наведені Aisberg, імпортовано як дані джерела, а не незалежно перевірено."
    if item.startswith("Read limit reached"):
        return "Досягнуто ліміту читання; зріз неповний."
    if item.startswith("Skipped ") and "malformed" in item:
        return "Некоректні або непідтримувані рядки пропущено; зріз може бути неповним."
    if item == "No claim was analyzed.":
        return "Порожнє твердження не аналізувалося."
    return item


def _claim_limitations_markdown(report: dict[str, Any]) -> str:
    source_items = [
        translate_claim_limitation(item)
        for item in report.get("limitations", [])
    ]
    source_items.extend(
        translate_claim_limitation(item)
        for item in report.get("source_limitations", [])
    )
    if report.get("error"):
        source_items.append("Твердження не передано для аналізу.")
    if report.get("dataset_status") == "unavailable":
        source_items.append("Файл локального джерела відсутній або недоступний.")
    if report.get("dataset_status") == "partial":
        source_items.append("Завантажений корпус частковий і може не містити всіх записів.")
    unique_items = list(dict.fromkeys(source_items))
    if not unique_items:
        unique_items.append("Додаткових обмежень не зафіксовано.")
    return "### Детальні обмеження перевірки\n\n" + "\n".join(
        f"- {item}" for item in unique_items
    )


def _claim_technical_data(report: dict[str, Any]) -> dict[str, Any]:
    return {
        "signals": report.get("signals", {}),
        "limitations": report.get("limitations", []),
        "source_limitations": report.get("source_limitations", []),
        "raw_output": report,
    }


def registry_search(
    query: str,
    registry_path: str | Path | None,
) -> dict[str, Any]:
    """Search an explicitly supplied local registry export."""
    if not query.strip():
        return {
            "query": query,
            "status": "invalid_input",
            "source_status": "not_checked",
            "sources": [],
            "matches": [],
            "limitations": ["Enter a non-empty search query."],
        }
    return (
        LocalRegistryAdapter(path=_optional_path(registry_path))
        .lookup(query)
        .to_dict()
    )


def registry_outputs(
    query: str,
    registry_path: str | Path | None,
) -> tuple[str, dict[str, Any]]:
    """Render local registry results for readers and retain the raw response."""
    result = registry_search(query, registry_path)
    lines = [
        "## Результат пошуку в локальному реєстрі",
        "",
        f"**Статус:** {_status_label(result.get('status'))}",
        f"**Джерело:** {_status_label(result.get('source_status'))}",
        f"**Знайдено записів:** {len(result.get('matches', []))}",
        "",
    ]
    matches = result.get("matches", [])
    if matches:
        for index, match in enumerate(matches[:10], start=1):
            lines.append(f"### {index}. {_markdown_text(match.get('name') or 'Запис без назви')}")
            if match.get("identifier"):
                lines.append(f"**Ідентифікатор:** {_markdown_code(match['identifier'])}")
            if match.get("registry_status"):
                lines.append(f"**Статус у файлі:** {_markdown_text(match['registry_status'])}")
            if match.get("source"):
                lines.append(f"**Файл:** {_markdown_text(match['source'])}")
            lines.append("")
    elif result.get("status") == "not_configured":
        lines.append("Вкажіть локальний CSV, JSON або JSONL-файл для пошуку.")
    elif result.get("status") == "unavailable":
        lines.append("Наданий локальний файл або каталог недоступний.")
    elif result.get("status") == "no_match":
        lines.append(
            "У наданому файлі збігів немає; це не доводить відсутність запису "
            "в інших реєстрах."
        )
    if result.get("status") == "unverified":
        lines.append(
            "Збіг у локальному витягу не підтверджує особу, чинність запису "
            "чи офіційний статус."
        )
    if result.get("status") == "invalid_input":
        lines.append("Введіть непорожній пошуковий запит.")
    if result.get("status") == "partial":
        lines.append("Частину файла не вдалося перевірити; результат неповний.")
    if result.get("status") in {"unverified", "no_match"}:
        lines.extend(
            [
                "",
                "### Межі результату",
                "",
                "- Пошук обмежений указаними локальними файлами.",
                "- Збіг не доводить особу або актуальний офіційний статус; "
                "відсутність збігу не доводить відсутність запису в інших джерелах.",
            ]
        )
    elif result.get("status") in {"not_configured", "unavailable", "partial"}:
        lines.extend(["", "### Межі результату", ""])
        lines.append(
            "- Пошук не охоплює реєстри або файли, які не були передані."
        )
    return "\n".join(lines), {"raw_output": result}


def inspect_media_file(media_path: str | Path | None) -> dict[str, Any]:
    """Inspect an explicitly selected local file without implying authenticity."""
    path = _optional_path(media_path)
    if path is None:
        return {
            "source": None,
            "status": "not_configured",
            "sha256": None,
            "size_bytes": None,
            "format": None,
            "format_detection": "not_checked",
            "mime_type": None,
            "metadata_status": "not_checked",
            "metadata": {},
            "authenticity_status": "unverified",
            "signals": {
                "hash_computed": False,
                "signature_detected": False,
                "extension_mismatch": None,
            },
            "limitations": ["Select a local media file to inspect."],
        }
    return inspect_media(path)


def media_outputs(media_path: str | Path | None) -> tuple[str, dict[str, Any]]:
    """Render measured media properties without implying authenticity."""
    result = inspect_media_file(media_path)
    lines = [
        "## Інспекція локального медіафайлу",
        "",
        f"**Статус файлу:** {_status_label(result.get('status'))}",
        "**Автентичність:** Не підтверджено (`unverified`)",
        "",
        f"**SHA-256:** {_markdown_code(result.get('sha256') or 'не обчислено')}",
        f"**Розмір:** {result.get('size_bytes') if result.get('size_bytes') is not None else 'не визначено'} байт",
        f"**Формат:** {_markdown_text(result.get('format') or 'не визначено')}",
        f"**Статус метаданих:** {_status_label(result.get('metadata_status'))}",
    ]
    metadata = result.get("metadata", {})
    if isinstance(metadata, dict):
        dimensions = [
            metadata.get("width"),
            metadata.get("height"),
        ]
        if all(isinstance(value, int) for value in dimensions):
            lines.append(f"**Роздільність:** {dimensions[0]} × {dimensions[1]} пікселів")
        exif_tags = metadata.get("exif_tags")
        if isinstance(exif_tags, dict):
            lines.append(f"**EXIF-полів:** {len(exif_tags)}")
    if result.get("metadata_status") == "not_present":
        lines.append("**EXIF:** у файлі не виявлено")
    lines.extend(["", "### Обмеження", ""])
    lines.extend(
        [
            "- Хеш, формат і метадані описують лише прочитаний файл; вони не "
            "доводять походження, історію редагувань або автентичність.",
            "- Зворотний пошук зображень і криміналістичний аналіз не виконувалися.",
        ]
    )
    if result.get("status") in {"not_configured", "unavailable"}:
        lines.append("Файл не передано або він недоступний; вимірювання не виконані.")
    if result.get("format_detection") == "extension_only":
        lines.append("Формат визначено лише за розширенням файла, не за сигнатурою.")
    if result.get("metadata_status") == "not_checked":
        lines.append("Метадані не перевірялися.")
    return "\n".join(lines), {"raw_output": result}


def _resolve_aisberg_path(path: str | Path | None) -> str | Path | None:
    configured = _optional_path(path)
    if configured is not None:
        return configured
    if DEFAULT_AISBERG_PATH.is_file():
        return DEFAULT_AISBERG_PATH
    return None


def create_demo(aisberg_path: str | Path | None = None) -> gr.Blocks:
    """Build the three-tab Gradio demo; no network source is contacted."""
    configured_path = _resolve_aisberg_path(aisberg_path)
    path_value = str(configured_path) if configured_path is not None else ""
    initial_claim_outputs = claim_outputs(PRESET_CLAIM, configured_path)

    with gr.Blocks(title="Politech Radar R — локальне демо") as demo:
        gr.Markdown(
            "# Politech Radar R · локальне демо\n"
            "Інструмент підсвічує контекст і можливі розбіжності для перевірки "
            "людиною — **це не автоматичний суддя істини**. Використовуються "
            "лише локальні файли; зовнішні API не викликаються."
        )
        with gr.Tab("Перевірка твердження"):
            aisberg_path_input = gr.Textbox(
                label="Шлях до локального Aisberg JSONL/JSON (необов'язково)",
                value=path_value,
                placeholder="data/aisberg_sample.jsonl",
            )
            claim_input = gr.Textbox(
                label="Текст твердження",
                value=PRESET_CLAIM,
                lines=3,
                max_lines=8,
            )
            with gr.Row():
                analyze_button = gr.Button("Перевірити твердження", variant="primary")
                preset_button = gr.Button("Показати кейс Охтирки: 12 vs 14")
            claim_report = gr.HTML(value=initial_claim_outputs[0])
            with gr.Accordion("Детальні обмеження перевірки", open=False):
                claim_limitations = gr.Markdown(value=initial_claim_outputs[1])
            with gr.Accordion("Технічні дані (JSON)", open=False):
                claim_technical = gr.JSON(
                    label="Сигнали, обмеження та повний результат",
                    value=initial_claim_outputs[2],
                )

            claim_outputs_list = [
                claim_report,
                claim_limitations,
                claim_technical,
            ]
            analyze_button.click(
                fn=claim_outputs,
                inputs=[claim_input, aisberg_path_input],
                outputs=claim_outputs_list,
            )
            preset_button.click(
                fn=lambda path: (PRESET_CLAIM, *claim_outputs(PRESET_CLAIM, path)),
                inputs=[aisberg_path_input],
                outputs=[claim_input, *claim_outputs_list],
            )

        with gr.Tab("Пошук у локальному реєстрі"):
            gr.Markdown(
                "Пошук виконується лише в указаному локальному CSV, JSON або "
                "JSONL. Статуси результату стосуються тільки цього файлу."
            )
            registry_path_input = gr.Textbox(
                label="Локальний файл або каталог реєстру",
                placeholder="data/registry.csv",
            )
            registry_query_input = gr.Textbox(label="Пошуковий запит")
            registry_button = gr.Button("Шукати в реєстрі", variant="primary")
            registry_result = gr.Markdown(
                "Вкажіть запит і локальний файл, щоб побачити результат."
            )
            with gr.Accordion("Технічні дані (JSON)", open=False):
                registry_technical = gr.JSON(label="Повна відповідь адаптера")
            registry_button.click(
                fn=registry_outputs,
                inputs=[registry_query_input, registry_path_input],
                outputs=[registry_result, registry_technical],
            )

        with gr.Tab("Інспекція медіа"):
            gr.Markdown(
                "Виберіть локальний файл для обчислення SHA-256 та огляду "
                "формату й доступних метаданих. EXIF і метадані **не доводять "
                "автентичність**."
            )
            media_input = gr.File(
                label="Локальний медіафайл",
                file_count="single",
                type="filepath",
            )
            media_button = gr.Button("Перевірити файл", variant="primary")
            media_result = gr.Markdown("Оберіть файл для інспекції.")
            with gr.Accordion("Технічні дані (JSON)", open=False):
                media_technical = gr.JSON(label="Повна відповідь адаптера")
            media_button.click(
                fn=media_outputs,
                inputs=media_input,
                outputs=[media_result, media_technical],
            )
    return demo


def main() -> None:
    parser = argparse.ArgumentParser(description="Run the local Gradio demo.")
    parser.add_argument("--port", type=int, default=7860)
    parser.add_argument(
        "--aisberg-path",
        default=os.environ.get("POLITECH_AISBERG_PATH"),
        help="Local Aisberg JSONL/JSON file; defaults to data/aisberg_sample.jsonl if present.",
    )
    args = parser.parse_args()
    os.environ["GRADIO_ANALYTICS_ENABLED"] = "False"
    demo = create_demo(args.aisberg_path)
    demo.launch(
        server_name="127.0.0.1",
        server_port=args.port,
        share=False,
        inbrowser=True,
    )


if __name__ == "__main__":
    main()
