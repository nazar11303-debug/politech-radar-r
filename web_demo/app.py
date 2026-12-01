"""Lightweight Gradio interface over the existing local analysis modules."""

from __future__ import annotations

import argparse
import os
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
            "error": "Enter a non-empty claim.",
            "dataset_status": dataset.status,
            "dataset_records_loaded": len(dataset.records),
            "source_limitations": dataset.limitations,
            "signals": {},
            "evidence": [],
            "numeric_discrepancies": [],
            "limitations": ["No claim was analyzed."],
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
) -> tuple[
    str,
    dict[str, Any],
    list[dict[str, Any]],
    list[dict[str, Any]],
    dict[str, list[str]],
]:
    """Format the claim result into separate Gradio output panels."""
    report = analyze_claim(claim, aisberg_path)
    if report.get("error"):
        summary = (
            f"### {report['error']}\n\n"
            f"Local Aisberg status: `{report['dataset_status']}`."
        )
    else:
        confidence = (
            "null" if report["confidence"] is None else str(report["confidence"])
        )
        summary = (
            f"### Verdict: `{report['verdict']}`\n\n"
            f"**Confidence:** `{confidence}` · "
            f"**Aisberg status:** `{report['dataset_status']}` · "
            f"**Records loaded:** {report['dataset_records_loaded']}"
        )
    limitations = {
        "data_source": report["source_limitations"],
        "analysis": report["limitations"],
    }
    return (
        summary,
        report["signals"],
        report["evidence"],
        report["numeric_discrepancies"],
        limitations,
    )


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

    with gr.Blocks(title="Politech Radar R — local analysis demo") as demo:
        gr.Markdown(
            "# Politech Radar R · local demo\n"
            "Context and discrepancy signals for human review — **not an automatic "
            "truth judge**. Local files only; no external APIs are called."
        )
        with gr.Tab("Claim analysis"):
            aisberg_path_input = gr.Textbox(
                label="Local Aisberg JSONL/JSON path (optional)",
                value=path_value,
                placeholder="data/aisberg_sample.jsonl",
            )
            claim_input = gr.Textbox(
                label="Claim",
                value=PRESET_CLAIM,
                lines=3,
                max_lines=8,
            )
            with gr.Row():
                analyze_button = gr.Button("Analyze claim", variant="primary")
                preset_button = gr.Button("Run Okhtyrka 12 vs 14 preset")
            claim_summary = gr.Markdown(value=initial_claim_outputs[0])
            with gr.Accordion("Possible numeric discrepancies", open=True):
                claim_discrepancies = gr.JSON(
                    label="Discrepancies",
                    value=initial_claim_outputs[3],
                )
            with gr.Accordion("Limitations and source status", open=True):
                claim_limitations = gr.JSON(
                    label="Limitations",
                    value=initial_claim_outputs[4],
                )
            with gr.Accordion("Signals", open=False):
                claim_signals = gr.JSON(
                    label="Signals",
                    value=initial_claim_outputs[1],
                )
            with gr.Accordion("Matched excerpts", open=False):
                claim_evidence = gr.JSON(
                    label="Evidence and source records",
                    value=initial_claim_outputs[2],
                )

            claim_outputs_list = [
                claim_summary,
                claim_signals,
                claim_evidence,
                claim_discrepancies,
                claim_limitations,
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

        with gr.Tab("Local registry search"):
            gr.Markdown(
                "Search only a supplied local CSV, JSON, or JSONL export. "
                "`unverified` matches do not establish official or current status; "
                "`no_match` applies only to the supplied file."
            )
            registry_path_input = gr.Textbox(
                label="Local registry file or directory",
                placeholder="data/registry.csv",
            )
            registry_query_input = gr.Textbox(label="Search query")
            registry_button = gr.Button("Search registry", variant="primary")
            registry_result = gr.JSON(label="Registry result and limitations")
            registry_button.click(
                fn=registry_search,
                inputs=[registry_query_input, registry_path_input],
                outputs=registry_result,
            )

        with gr.Tab("Media inspection"):
            gr.Markdown(
                "Select a local file for SHA-256, format, and supported metadata "
                "inspection. EXIF and file metadata do **not** prove authenticity."
            )
            media_input = gr.File(
                label="Local media file",
                file_count="single",
                type="filepath",
            )
            media_button = gr.Button("Inspect media", variant="primary")
            media_result = gr.JSON(label="Media measurements and limitations")
            media_button.click(
                fn=inspect_media_file,
                inputs=media_input,
                outputs=media_result,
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
