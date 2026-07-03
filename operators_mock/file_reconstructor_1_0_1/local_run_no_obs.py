"""Local file reconstruction runner without OBS download/upload.

This script is intentionally ignored by Git. It is for local debugging only.
Example:

uv run python operators_mock/file_reconstructor_1_0_0/local_run_no_obs.py ^
  --raw operators_mock/file_reconstructor_1_0_0/temp/debug/input/sample.pdf ^
  --parsed operators_mock/file_reconstructor_1_0_0/temp/debug/input/sample.jsonl ^
  --output-dir operators_mock/file_reconstructor_1_0_0/temp/local-no-obs ^
  --disable-vl
"""

from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path
from typing import Any, Dict


SCRIPT_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(SCRIPT_DIR))

from gen_annotator import (  # noqa: E402
    CONFIG_ENV_VAR,
    FileAssetAnnotator,
    build_runtime_config,
    load_config,
    write_runtime_config,
)
from reconstruct_quality_eval import run_quality_eval_for_reconstruct  # noqa: E402


def _service_config(args: argparse.Namespace, prefix: str) -> Dict[str, Any]:
    config: Dict[str, Any] = {}
    for key in ("base_url", "api_key", "model_name", "uid", "gid", "timeout", "max_concurrency", "full_pdf_timeout"):
        value = getattr(args, f"{prefix}_{key}", None)
        if value not in (None, ""):
            config[key] = value
    return config


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Run file reconstruction locally without OBS.")
    parser.add_argument("--raw", required=True, help="Local raw file path: .pdf/.docx/.txt")
    parser.add_argument("--parsed", default="", help="Optional local parsed JSON/JSONL path")
    parser.add_argument(
        "--output-dir",
        default=str(SCRIPT_DIR / "temp" / "local-no-obs"),
        help="Local output directory for docx and intermediate files",
    )
    parser.add_argument("--runtime-config", default="", help="Optional runtime_config.yaml path")
    parser.add_argument("--disable-vl", action="store_true", help="Skip local VL enrichment during this run")
    parser.add_argument("--skip-quality-eval", action="store_true", help="Skip reconstruct quality evaluation")

    parser.add_argument("--llm-base-url", default="")
    parser.add_argument("--llm-api-key", default="")
    parser.add_argument("--llm-model-name", default="")
    parser.add_argument("--llm-uid", default="")
    parser.add_argument("--llm-gid", default="")
    parser.add_argument("--llm-timeout", default="")

    parser.add_argument("--vl-base-url", default="")
    parser.add_argument("--vl-api-key", default="")
    parser.add_argument("--vl-model-name", default="")
    parser.add_argument("--vl-uid", default="")
    parser.add_argument("--vl-gid", default="")
    parser.add_argument("--vl-timeout", default="")
    parser.add_argument("--vl-max-concurrency", default="")
    parser.add_argument("--vl-full-pdf-timeout", default="")
    return parser.parse_args()


def ensure_runtime_config(args: argparse.Namespace, output_dir: Path) -> None:
    if args.runtime_config:
        os.environ[CONFIG_ENV_VAR] = str(Path(args.runtime_config).expanduser().resolve())
        return
    if os.environ.get(CONFIG_ENV_VAR):
        return

    inputs = {
        "llm_service": _service_config(args, "llm"),
        "vl_service": _service_config(args, "vl"),
    }
    runtime_config = build_runtime_config(load_config(), inputs, {})
    os.environ[CONFIG_ENV_VAR] = write_runtime_config(str(output_dir), runtime_config)


def main() -> int:
    args = parse_args()
    raw_path = Path(args.raw).expanduser().resolve()
    parsed_path = Path(args.parsed).expanduser().resolve() if args.parsed else None
    output_dir = Path(args.output_dir).expanduser().resolve()
    output_dir.mkdir(parents=True, exist_ok=True)

    if not raw_path.exists():
        raise FileNotFoundError(f"raw file not found: {raw_path}")
    parsed_text = ""
    if parsed_path:
        if not parsed_path.exists():
            raise FileNotFoundError(f"parsed file not found: {parsed_path}")
        parsed_text = parsed_path.read_text(encoding="utf-8")

    ensure_runtime_config(args, output_dir)

    annotator = FileAssetAnnotator(str(raw_path), parsed_text, str(output_dir))
    if args.disable_vl:
        annotator.enrich_with_local_vl = lambda candidates, structured_lines: (candidates, structured_lines)

    ok = annotator.annotate()
    print(f"ok={ok}")
    print(f"result_docx={annotator.result_docx_path}")
    print(f"annotate_result={annotator.annotate_result_path}")
    print(f"useful_response={annotator.useful_response_path}")
    print(f"title_candidates={annotator.candidates_path}")
    print(f"text_splits={annotator.text_split_path}")
    if ok and not args.skip_quality_eval:
        quality_eval_kwargs: Dict[str, Any] = {
            "annotate_result_path": annotator.annotate_result_path,
            "raw_file_path": str(raw_path),
            "output_dir": str(output_dir),
            "fallback_reference_text": annotator.get_quality_reference_text(),
            "preferred_reference_source": getattr(annotator, "preferred_quality_reference_source", "raw_file"),
        }
        manual_check_reason = str(getattr(annotator, "quality_manual_check_reason", "") or "").strip()
        if manual_check_reason:
            quality_eval_kwargs["manual_check_reason"] = manual_check_reason
        quality_eval = run_quality_eval_for_reconstruct(**quality_eval_kwargs)
        print("quality_eval_success=", quality_eval.get("success"))
        print("quality_eval_pass=", quality_eval.get("pass"))
        print("quality_eval_manual_check=", quality_eval.get("manual_check"))
        print("quality_eval_decision_level=", quality_eval.get("decision_level"))
        print("quality_eval_path=", quality_eval.get("eval_path"))
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
