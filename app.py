"""Root entry point for the Politech Radar R public-facing local demo."""

from __future__ import annotations

import html
import logging
import os
import re
from pathlib import Path
from typing import Any

import gradio as gr

from web_demo.app import (
    PRESET_CLAIM,
    analyze_claim,
    translate_claim_limitation,
)


LOGGER = logging.getLogger(__name__)
DEFAULT_AISBERG_PATH = Path("data/aisberg_sample.jsonl")
MATCHED_TERM_PATTERN = re.compile(r"[^\W_]{2,}(?:[-'’][^\W_]+)*", re.UNICODE)

CUSTOM_CSS = """
body,.gradio-container {
    background: #0b0f17 !important;
    color: #e5e7eb !important;
    font-family: Inter, ui-sans-serif, system-ui, -apple-system, "Segoe UI", sans-serif !important;
}
.gradio-container { max-width: 1080px !important; }
.hero { padding: 1.4rem 0 .4rem; }
.hero h1 { margin: 0 0 .35rem; letter-spacing: -.03em; }
.hero p { color: #94a3b8; font-size: .95rem; margin: 0; }
.input-panel,.result-card,.evidence-card {
    background: #111827 !important;
    border: 1px solid #263244 !important;
    border-radius: 16px !important;
}
.result-card,.evidence-card { padding: 1rem 1.15rem; margin: .8rem 0; }
.status-row { display:flex; align-items:center; gap:.7rem; flex-wrap:wrap; }
.status-badge {
    display:inline-flex; align-items:center; gap:.4rem; border-radius:999px;
    padding:.35rem .75rem; font-weight:700; background:#422006; color:#fbbf24;
}
.status-badge.no-data { background:#1f2937; color:#cbd5e1; }
.status-badge.confirmed { background:#052e16; color:#86efac; }
.metrics { color:#cbd5e1; margin:.8rem 0 0; font-size:.92rem; }
.discrepancy {
    border:1px solid #7f1d1d; border-left:5px solid #ef4444; border-radius:14px;
    background:#2a1116; color:#fee2e2; padding:1rem 1.15rem; margin:.8rem 0;
}
.discrepancy h3 { margin:.1rem 0 .65rem; color:#fca5a5; }
.number-pair { font-size:1.55rem; font-weight:800; letter-spacing:-.02em; }
.channel-line { margin:.55rem 0 0; color:#fecaca; }
.section-title { margin:1.35rem 0 .4rem; font-size:1.2rem; }
.source-note { color:#94a3b8; font-size:.85rem; margin:0 0 .6rem; }
.evidence-card h3 { font-size:1rem; margin:0 0 .35rem; }
.evidence-meta { color:#94a3b8; font-size:.84rem; margin-bottom:.65rem; }
.evidence-text { line-height:1.65; white-space:pre-wrap; }
.matched-term { color:#fff; background:#334155; border-radius:4px; padding:0 .12rem; }
.warning-line { color:#cbd5e1; font-size:.9rem; margin:.9rem 0; }
.limitations { color:#cbd5e1; line-height:1.6; }
.limitations li { margin:.25rem 0; }
.gradio-container textarea,.gradio-container input {
    background:#0f172a !important; color:#f8fafc !important; border-color:#334155 !important;
}
button.primary { background:#f97316 !important; border-color:#f97316 !important; }
button.secondary { background:#1e293b !important; border-color:#334155 !important; }
"""


def get_aisberg_path() -> Path:
    """Use AISBERG_PATH when set, otherwise the repository-relative sample path."""
    configured = os.environ.get("AISBERG_PATH", "").strip()
    return Path(configured).expanduser() if configured else DEFAULT_AISBERG_PATH


def _highlight_terms(text: str, terms: list[str]) -> str:
    ordered_terms = sorted(
        {term for term in terms if isinstance(term, str) and term},
        key=len,
        reverse=True,
    )
    if not ordered_terms:
        return html.escape(text)
    pattern = re.compile(
        r"(?<!\w)(?:"
        + "|".join(re.escape(term) for term in ordered_terms)
        + r")(?!\w)",
        re.IGNORECASE | re.UNICODE,
    )
    matches = [
        (match.start(), match.end())
        for match in pattern.finditer(text)
    ]

    fragments: list[str] = []
    cursor = 0
    for start, end in matches:
        if start < cursor:
            continue
        fragments.append(html.escape(text[cursor:start]))
        fragments.append(
            f'<strong class="matched-term">{html.escape(text[start:end])}</strong>'
        )
        cursor = end
    fragments.append(html.escape(text[cursor:]))
    return "".join(fragments)


def _clean_excerpt(value: Any) -> str:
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
    text = re.sub(r"\[url\]", "", text, flags=re.IGNORECASE)
    text = re.sub(r"(?<!\\)(?:\*\*|__|\*|_)", "", text)
    return re.sub(r"[ \t]+", " ", text).strip()


def _format_quantity(value: Any, unit: Any) -> str:
    unit_text = "відсотків" if unit == "percent" else str(unit or "")
    return f"{html.escape(str(value))}{' ' + html.escape(unit_text) if unit_text else ''}"


def _render_discrepancies(report: dict[str, Any]) -> str:
    signals = report.get("signals", {})
    if not signals.get("contradiction_detected"):
        return ""
    discrepancies = signals.get("numeric_discrepancies", [])
    if not discrepancies:
        return (
            '<section class="discrepancy"><h3>⚠️ Виявлено розбіжність у цифрах</h3>'
            "<p>Докладні значення сигналу недоступні для показу.</p></section>"
        )

    cards = []
    for item in discrepancies:
        values = item.get("values", [])
        units = item.get("units", [])
        quantities = [
            _format_quantity(value, units[index] if index < len(units) else None)
            for index, value in enumerate(values)
        ]
        channels = [
            html.escape(channel)
            for channel in item.get("channels", [])
            if isinstance(channel, str) and channel.strip()
        ]
        pair = ' <span class="number-vs">vs</span> '.join(quantities)
        channel_line = (
            f'<p class="channel-line"><strong>Канали:</strong> {" · ".join(channels)}</p>'
            if channels
            else ""
        )
        cards.append(
            '<section class="discrepancy">'
            "<h3>⚠️ Виявлено розбіжність у цифрах</h3>"
            f'<div class="number-pair">{pair}</div>'
            f"{channel_line}"
            "<p>Це контекстні згадки, а не підтвердження правильності будь-якої цифри.</p>"
            "</section>"
        )
    return "".join(cards)


def _render_evidence(report: dict[str, Any]) -> str:
    evidence = [
        item
        for item in report.get("evidence", [])
        if isinstance(item, dict) and item.get("text_excerpt")
    ]
    cards = []
    for item in evidence:
        metadata = item.get("metadata")
        metadata = metadata if isinstance(metadata, dict) else {}
        channel = metadata.get("channel") or item.get("source") or "Канал не вказано"
        timestamp = item.get("timestamp")
        date_text = str(timestamp)[:10] if timestamp else "Дату не вказано"
        record_id = item.get("record_id") or "ID не вказано"
        excerpt = _clean_excerpt(item.get("text_excerpt", ""))
        matched_terms = item.get("matched_terms", [])
        highlighted = _highlight_terms(
            excerpt,
            matched_terms if isinstance(matched_terms, list) else [],
        )
        cards.append(
            '<article class="evidence-card">'
            f"<h3>{html.escape(str(channel))}</h3>"
            f'<div class="evidence-meta">{html.escape(date_text)} · '
            f"ID: {html.escape(str(record_id))}</div>"
            f'<div class="evidence-text">{highlighted}</div>'
            "</article>"
        )
    if not cards:
        return '<p class="source-note">У наданому корпусі збігів не знайдено.</p>'
    return "".join(cards)


def _render_limitations(report: dict[str, Any]) -> str:
    limitations = report.get("limitations", [])
    source_limitations = report.get("source_limitations", [])
    items = [
        translate_claim_limitation(item)
        for item in [*limitations, *source_limitations]
        if isinstance(item, str)
    ]
    if report.get("dataset_status") in {"not_configured", "unavailable"}:
        items.append(
            "Файл даних не знайдено. Покладіть aisberg_sample.jsonl у data/ "
            "або задайте AISBERG_PATH."
        )
    unique_items = list(dict.fromkeys(items))
    if not unique_items:
        unique_items.append("Додаткових обмежень не зафіксовано.")
    return (
        '<section class="result-card limitations"><h2 class="section-title">'
        "Обмеження</h2><ul>"
        + "".join(f"<li>{html.escape(item)}</li>" for item in unique_items)
        + "</ul></section>"
    )


def render_report(report: dict[str, Any]) -> str:
    """Format the shared analyzer result as a readable, non-JSON report."""
    if report.get("error"):
        return (
            '<section class="result-card"><span class="status-badge no-data">'
            "⚪ Немає даних</span>"
            f"<p>{html.escape(str(report['error']))}</p></section>"
        )

    dataset_status = report.get("dataset_status")
    verdict = report.get("verdict", "unverified")
    has_data = dataset_status in {"available", "partial"}
    if not has_data:
        badge = '<span class="status-badge no-data">⚪ Немає даних</span>'
    elif verdict == "confirmed":
        badge = '<span class="status-badge confirmed">🟢 Підтверджено</span>'
    else:
        badge = '<span class="status-badge">🟡 Не підтверджено</span>'

    signals = report.get("signals", {})
    records_count = report.get("dataset_records_loaded", 0)
    matched_count = signals.get("matched_record_count", 0)
    confidence = report.get("confidence")
    confidence_text = "null" if confidence is None else html.escape(str(confidence))
    metrics = (
        f"Опрацьовано записів: {records_count} · "
        f"Збігів за термінами: {matched_count} · "
        f"Confidence: {confidence_text}"
    )
    missing_data_notice = ""
    if not has_data:
        missing_data_notice = (
            '<p class="source-note">Файл даних не знайдено. Покладіть '
            "aisberg_sample.jsonl у data/ або задайте AISBERG_PATH.</p>"
        )

    return (
        '<section class="result-card">'
        f'<div class="status-row">{badge}<span class="source-note">'
        f"Джерело: {html.escape(str(dataset_status))}</span></div>"
        f'<p class="metrics">{html.escape(metrics)}</p>'
        f"{missing_data_notice}</section>"
        + _render_discrepancies(report)
        + '<h2 class="section-title">Знайдені уривки в джерелах</h2>'
        + _render_evidence(report)
        + '<p class="warning-line">⚠️ Дописи показують контекст і можливі '
        "розбіжності, але не підтверджують факт; вердикт залишається "
        "unverified.</p>"
        + _render_limitations(report)
    )


def _run_analysis(claim: str, progress: Any) -> str:
    if not claim.strip():
        gr.Warning("Введіть твердження для перевірки.")
        return '<p class="source-note">Введіть текст твердження.</p>'
    try:
        progress(0.1, desc="Завантаження локального зрізу")
        report = analyze_claim(claim, get_aisberg_path())
        progress(1, desc="Аналіз завершено")
    except Exception as error:
        LOGGER.exception("Local claim analysis failed")
        gr.Warning(f"Не вдалося виконати аналіз ({type(error).__name__}).")
        return (
            '<section class="result-card"><span class="status-badge no-data">'
            "⚪ Аналіз недоступний</span>"
            "<p>Перевірте файл даних і повторіть спробу.</p></section>"
        )
    return render_report(report)


def analyze_claim_ui(claim: str, progress: gr.Progress = gr.Progress()) -> str:
    return _run_analysis(claim, progress)


def show_okhtyrka_preset(
    progress: gr.Progress = gr.Progress(),
) -> tuple[str, str]:
    return PRESET_CLAIM, _run_analysis(PRESET_CLAIM, progress)


def create_app() -> gr.Blocks:
    with gr.Blocks(
        title="Politech Radar R · Demo",
        theme=gr.themes.Base(),
        css=CUSTOM_CSS,
    ) as demo:
        gr.HTML(
            '<header class="hero"><h1>Politech Radar R · Demo</h1>'
            '<p>Інструмент підсвічує контекст і можливі розбіжності. '
            "Це не автоматичний суддя істини.</p></header>"
        )
        with gr.Group(elem_classes=["input-panel"]):
            claim_input = gr.Textbox(
                label="Твердження",
                placeholder="Введіть твердження для перевірки...",
                lines=3,
                max_lines=8,
            )
            with gr.Row():
                verify_button = gr.Button("Перевірити", variant="primary")
                preset_button = gr.Button(
                    "Показати кейс Охтирка 12 vs 14",
                    variant="secondary",
                )
        report_output = gr.HTML()
        verify_button.click(
            fn=analyze_claim_ui,
            inputs=claim_input,
            outputs=report_output,
        )
        preset_button.click(
            fn=show_okhtyrka_preset,
            inputs=None,
            outputs=[claim_input, report_output],
        )
    return demo


def main() -> None:
    os.environ["GRADIO_ANALYTICS_ENABLED"] = "False"
    create_app().launch(
        server_name="127.0.0.1",
        server_port=int(os.environ.get("PORT", "7860")),
        share=False,
        inbrowser=True,
    )


if __name__ == "__main__":
    main()
