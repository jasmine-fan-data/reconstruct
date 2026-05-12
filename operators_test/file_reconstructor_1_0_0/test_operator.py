"""file_reconstructor_1_0_0 unit tests.

Run: uv run pytest operators_test/file_reconstructor_1_0_0/test_operator.py -v
"""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any

from operators_test.utils import (
    assert_response_shape,
    load_operator_main,
    operator_dir,
    output_param_ids,
)


ROOT_DIR = Path(__file__).resolve().parents[2]
OPERATOR_DIR = operator_dir("file_reconstructor_1_0_0", ROOT_DIR)


def _base_inputs(tmp_path: Path, **overrides: Any) -> dict[str, Any]:
    inputs: dict[str, Any] = {
        "task_id": "file-reconstructor-test",
        "raw_uri": "obs://bucket/raw/pass_doc.txt",
        "parsed_uri": "obs://bucket/parsed/pass_doc.json",
        "output_uri": "obs://bucket/output/pass_doc_结果.docx",
        "batch_mode": False,
        "obs_config": {
            "endpoint": "http://mock-minio:9000",
            "access_key": "test-access-key",
            "secret_key": "test-secret-key",
            "bucket": "bucket",
            "temp_root": str(tmp_path / "temp"),
            "keep_temp_on_failure": True,
            "keep_temp_on_success": True,
            "ssl_verify": False,
        },
        "llm_service": {
            "base_url": "http://mock-llm/v1/chat/completions",
            "api_key": "test-llm-api-key",
            "model_name": "test-llm-model",
        },
        "vl_service": {
            "base_url": "http://mock-vl/v1/chat/completions",
            "api_key": "test-vl-api-key",
            "model_name": "test-vl-model",
        },
    }
    inputs.update(overrides)
    return inputs


def _quality_result(raw_file_path: str | Path) -> dict[str, Any]:
    stem = Path(raw_file_path).stem
    base = {
        "enabled": True,
        "success": True,
        "pass": False,
        "manual_check": False,
        "decision_level": "fail",
        "grade": "D",
        "decision_reason": "不通过：测试质量不通过。",
        "chunk_count": 3,
        "similarity": 0.65,
        "coverage_ratio": 0.5,
        "order_score": 0.7,
        "length_pass": True,
        "report_path": str(Path(raw_file_path).with_name(f"{stem}_chunk_eval.json")),
        "error": "",
    }
    if "eval_failed" in stem:
        return {
            **base,
            "success": False,
            "decision_level": "eval_failed",
            "grade": "F",
            "decision_reason": "质量评估执行失败：mock error",
            "chunk_count": 0,
            "similarity": 0.0,
            "coverage_ratio": 0.0,
            "order_score": 0.0,
            "length_pass": False,
            "report_path": "",
            "error": "mock error",
        }
    if "manual" in stem:
        return {
            **base,
            "manual_check": True,
            "decision_level": "manual_check",
            "grade": "C",
            "decision_reason": "人工复核：测试人工复核。",
            "similarity": 0.75,
            "coverage_ratio": 0.61,
            "order_score": 0.84,
        }
    if "quality_fail" in stem:
        return base
    return {
        **base,
        "pass": True,
        "decision_level": "direct_pass",
        "grade": "A",
        "decision_reason": "通过：测试质量通过。",
        "similarity": 0.91,
        "coverage_ratio": 0.88,
        "order_score": 0.96,
    }


def _install_mock_runtime(monkeypatch, tmp_path: Path, objects: list[dict[str, Any]] | None = None):
    gen_annotator = sys.modules["gen_annotator"]

    class MockStorageClient:
        uploads: list[tuple[str, str]] = []

        def __init__(self, config: dict[str, Any]):
            self.config = config

        def download_file(self, obs_uri: str, local_path: str) -> str:
            path = Path(local_path)
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text("一、测试\n这是模拟原文内容。", encoding="utf-8")
            return str(path)

        def read_text(self, obs_uri: str, encoding: str = "utf-8") -> str:
            return json.dumps({"text": "parsed text"}, ensure_ascii=False)

        def upload_file(self, local_path: str, obs_uri: str) -> None:
            self.uploads.append((local_path, obs_uri))

        def list_objects(self, bucket: str, prefix: str = "", max_items: int | None = None):
            return objects or []

    class MockAnnotator:
        def __init__(self, original_file_path: str, parsed_file_str: str, result_dir: str):
            self.original_file_path = original_file_path
            self.parsed_file_str = parsed_file_str
            self.result_dir = result_dir
            self.file_name = Path(original_file_path).stem
            self.annotate_result_path = str(Path(result_dir) / f"{self.file_name}_annotate_result.json")
            self.result_docx_path = str(Path(result_dir) / f"{self.file_name}_结果.docx")

        def annotate(self) -> bool:
            Path(self.result_dir).mkdir(parents=True, exist_ok=True)
            Path(self.annotate_result_path).write_text(
                json.dumps([{"content": "一、测试"}, {"content": "这是模拟重构内容。"}], ensure_ascii=False),
                encoding="utf-8",
            )
            Path(self.result_docx_path).write_bytes(b"fake docx")
            return True

    def mock_quality_eval(annotate_result_path: str, raw_file_path: str, output_dir: str):
        return _quality_result(raw_file_path)

    monkeypatch.setattr(gen_annotator, "ObsStorageClient", MockStorageClient)
    monkeypatch.setattr(gen_annotator, "FileAssetAnnotator", MockAnnotator)
    monkeypatch.setattr(gen_annotator, "run_quality_eval_for_reconstruct", mock_quality_eval)


def test_missing_raw_uri_returns_400(tmp_path):
    main = load_operator_main(OPERATOR_DIR)
    result = main.run(_base_inputs(tmp_path, raw_uri=""))
    assert result["code"] == 400
    assert "raw_uri" in result["msg"]


def test_missing_output_uri_returns_400(tmp_path):
    main = load_operator_main(OPERATOR_DIR)
    result = main.run(_base_inputs(tmp_path, output_uri=""))
    assert result["code"] == 400
    assert "output_uri" in result["msg"]


def test_unsupported_raw_suffix_returns_400(tmp_path):
    main = load_operator_main(OPERATOR_DIR)
    result = main.run(_base_inputs(tmp_path, raw_uri="obs://bucket/raw/file.exe"))
    assert result["code"] == 400
    assert "raw_uri" in result["msg"]


def test_single_success_returns_quality_eval(monkeypatch, tmp_path):
    main = load_operator_main(OPERATOR_DIR)
    _install_mock_runtime(monkeypatch, tmp_path)

    result = main.run(_base_inputs(tmp_path))

    assert_response_shape(result)
    assert result["code"] == 200
    data = result["data"]
    assert data["mode"] == "single"
    assert data["result_docx_uri"] == "obs://bucket/output/pass_doc_结果.docx"
    assert data["quality_eval"]["success"] is True
    assert data["quality_eval"]["pass"] is True
    assert data["quality_eval"]["decision_level"] == "direct_pass"
    assert "vl_diagnostics" not in data


def test_quality_eval_failure_does_not_block_reconstruct(monkeypatch, tmp_path):
    main = load_operator_main(OPERATOR_DIR)
    _install_mock_runtime(monkeypatch, tmp_path)

    result = main.run(
        _base_inputs(
            tmp_path,
            raw_uri="obs://bucket/raw/eval_failed_doc.txt",
            parsed_uri="obs://bucket/parsed/eval_failed_doc.json",
            output_uri="obs://bucket/output/eval_failed_doc_结果.docx",
        )
    )

    assert result["code"] == 200
    quality = result["data"]["quality_eval"]
    assert quality["success"] is False
    assert quality["pass"] is False
    assert quality["decision_level"] == "eval_failed"
    assert "mock error" in quality["error"]


def test_batch_quality_summary_counts(monkeypatch, tmp_path):
    main = load_operator_main(OPERATOR_DIR)
    objects = [
        {"key": "raw/pass_doc.txt"},
        {"key": "raw/manual_doc.txt"},
        {"key": "raw/quality_fail_doc.txt"},
        {"key": "raw/eval_failed_doc.txt"},
    ]
    _install_mock_runtime(monkeypatch, tmp_path, objects=objects)

    result = main.run(
        _base_inputs(
            tmp_path,
            task_id="batch-test",
            raw_uri="obs://bucket/raw/",
            parsed_uri="obs://bucket/parsed/",
            output_uri="obs://bucket/output/",
            batch_mode=True,
        )
    )

    assert result["code"] == 200
    data = result["data"]
    assert data["mode"] == "batch"
    assert data["processed"] == 4
    assert data["succeeded"] == 4
    assert data["failed"] == 0
    assert data["quality_eval_succeeded"] == 3
    assert data["quality_eval_failed"] == 1
    assert data["quality_passed"] == 1
    assert data["quality_manual_check"] == 1
    assert data["quality_failed"] == 1
    assert len(data["results"]) == 4


def test_operator_yml_contains_quality_outputs():
    ids = set(output_param_ids(OPERATOR_DIR))
    assert "quality_eval" in ids
    assert "quality_eval_succeeded" in ids
    assert "quality_eval_failed" in ids
    assert "quality_passed" in ids
    assert "quality_manual_check" in ids
    assert "quality_failed" in ids


def _dummy_annotator(gen_annotator, tmp_path: Path):
    annotator = gen_annotator.FileAssetAnnotator.__new__(gen_annotator.FileAssetAnnotator)
    annotator.doc_uuid = "test-doc"
    annotator.file_name = "test_file"
    annotator.parsed_payload = None
    annotator.work_dir = str(tmp_path)
    annotator.vl_pages_path = str(tmp_path / "test_file_vl_pages.json")
    annotator.vl_diagnostics_path = str(tmp_path / "test_file_vl_diagnostics.json")
    annotator.build_vl_page_messages = lambda image_url, page_number: []
    annotator.validate_runtime_config = lambda require_vl=False: None
    annotator.get_config_value = lambda section, key: "mock-model" if key == "model" else ""
    annotator.get_config_int = lambda section, key: 1
    return annotator


class _MockVlResponse:
    def __init__(self, content: str):
        self._content = content
        self.text = content

    def json(self):
        return {"choices": [{"message": {"content": self._content}}]}


def test_vl_bad_json_retry_success(monkeypatch, tmp_path):
    load_operator_main(OPERATOR_DIR)
    gen_annotator = sys.modules["gen_annotator"]
    annotator = _dummy_annotator(gen_annotator, tmp_path)
    calls = [
        _MockVlResponse('{"content_blocks": [{"text": "bad"}'),
        _MockVlResponse(json.dumps({"content_blocks": [{"kind": "paragraph", "text": "ok"}]})),
    ]

    def mock_post_json_with_retry(endpoint, payload, headers, timeout):
        return calls.pop(0)

    monkeypatch.setattr(gen_annotator, "post_json_with_retry", mock_post_json_with_retry)
    diagnostics: list[dict[str, Any]] = []

    page = {"page_number": 1, "image_url": "data:image/png;base64,test"}
    result = annotator.parse_single_vl_page("mock.pdf", page, "mock", {}, 1, "model", diagnostics)

    assert result["content_blocks"] == [{"kind": "paragraph", "text": "ok"}]
    assert len(diagnostics) == 1
    assert diagnostics[0]["page_number"] == 1
    assert diagnostics[0]["attempt"] == 1
    assert diagnostics[0]["fallback_action"] == "retry"


def test_vl_bad_json_fallback_to_pdf_text(monkeypatch, tmp_path):
    load_operator_main(OPERATOR_DIR)
    gen_annotator = sys.modules["gen_annotator"]
    annotator = _dummy_annotator(gen_annotator, tmp_path)

    monkeypatch.setattr(
        gen_annotator,
        "post_json_with_retry",
        lambda endpoint, payload, headers, timeout: _MockVlResponse('{"content_blocks": [{"text": "bad"}'),
    )
    monkeypatch.setattr(
        gen_annotator,
        "render_pdf_pages",
        lambda pdf_path: [{"page_number": 2, "image_url": "data:image/png;base64,test"}],
    )
    monkeypatch.setattr(annotator, "extract_pdf_page_text", lambda pdf_path, page_number: "fallback text")

    page_results = annotator.parse_pages_with_vl("mock.pdf")

    assert page_results == [{
        "page_number": 2,
        "title_candidates": [],
        "content_blocks": [{"kind": "paragraph", "text": "fallback text"}],
    }]
    diagnostics = json.loads(Path(annotator.vl_diagnostics_path).read_text(encoding="utf-8"))
    assert len(diagnostics) == 2
    assert diagnostics[-1]["fallback_action"] == "pdf_text_fallback"


def test_vl_bad_json_skip_empty_page(monkeypatch, tmp_path):
    load_operator_main(OPERATOR_DIR)
    gen_annotator = sys.modules["gen_annotator"]
    annotator = _dummy_annotator(gen_annotator, tmp_path)

    monkeypatch.setattr(
        gen_annotator,
        "post_json_with_retry",
        lambda endpoint, payload, headers, timeout: _MockVlResponse('{"content_blocks": [{"text": "bad"}'),
    )
    monkeypatch.setattr(annotator, "extract_pdf_page_text", lambda pdf_path, page_number: "")

    page = {"page_number": 3, "image_url": "data:image/png;base64,test"}
    diagnostics: list[dict[str, Any]] = []
    result = annotator.parse_single_vl_page("mock.pdf", page, "mock", {}, 1, "model", diagnostics)

    assert result == {"page_number": 3, "title_candidates": [], "content_blocks": []}
    assert diagnostics[-1]["fallback_action"] == "skip_empty_page"
