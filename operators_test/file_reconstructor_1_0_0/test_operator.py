"""file_reconstructor_1_0_0 unit tests.

Run: uv run pytest operators_test/file_reconstructor_1_0_0/test_operator.py -v
"""

from __future__ import annotations

import json
import logging
import sys
import uuid
from pathlib import Path
from typing import Any

import pytest
import yaml
from docx import Document

from operators_test.utils import (
    assert_response_shape,
    load_operator_main,
    operator_dir,
    output_param_ids,
)


ROOT_DIR = Path(__file__).resolve().parents[2]
OPERATOR_DIR = operator_dir("file_reconstructor_1_0_0", ROOT_DIR)


def _close_logger_handlers(logger):
    for handler in list(logger.handlers):
        logger.removeHandler(handler)
        handler.close()


def test_logger_defaults_to_stdout_without_creating_log_directory(tmp_path):
    load_operator_main(OPERATOR_DIR)
    log_module = sys.modules["log"]
    logger = log_module.init_logger(
        name=f"stdout-only-{uuid.uuid4().hex}",
        log_dir=tmp_path / "logs",
    )
    try:
        assert not (tmp_path / "logs").exists()
        assert len(logger.handlers) == 1
        assert type(logger.handlers[0]) is logging.StreamHandler
        assert logger.handlers[0].stream is sys.stdout
        assert logger.propagate is False
    finally:
        _close_logger_handlers(logger)


def test_logger_repeated_initialization_does_not_duplicate_stdout_handler(tmp_path):
    load_operator_main(OPERATOR_DIR)
    log_module = sys.modules["log"]
    name = f"reused-{uuid.uuid4().hex}"
    logger = log_module.init_logger(name=name, log_dir=tmp_path / "logs")
    same_logger = log_module.init_logger(name=name, log_dir=tmp_path / "logs")
    try:
        assert same_logger is logger
        assert len(logger.handlers) == 1
        assert type(logger.handlers[0]) is logging.StreamHandler
    finally:
        _close_logger_handlers(logger)


def test_logger_can_enable_then_disable_file_logging(tmp_path):
    load_operator_main(OPERATOR_DIR)
    log_module = sys.modules["log"]
    name = f"switchable-{uuid.uuid4().hex}"
    logger = log_module.init_logger(
        name=name,
        log_dir=tmp_path / "logs",
        enable_file=True,
    )
    logger.info("written to file")
    file_handlers = [
        handler
        for handler in logger.handlers
        if isinstance(handler, logging.FileHandler)
    ]
    assert len(file_handlers) == 1
    original_file_handler = file_handlers[0]
    file_path = Path(original_file_handler.baseFilename)
    assert file_path.exists()
    assert "written to file" in file_path.read_text(encoding="utf-8")

    moved_logger = log_module.init_logger(
        name=name,
        log_dir=tmp_path / "other-logs",
        enable_file=True,
    )
    moved_file_handlers = [
        handler
        for handler in moved_logger.handlers
        if isinstance(handler, logging.FileHandler)
    ]
    assert moved_logger is logger
    assert len(moved_file_handlers) == 1
    assert original_file_handler.stream is None
    assert Path(moved_file_handlers[0].baseFilename).parent == (tmp_path / "other-logs").resolve()
    moved_file_handler = moved_file_handlers[0]

    same_logger = log_module.init_logger(
        name=name,
        log_dir=tmp_path / "logs",
        enable_file=False,
    )
    try:
        assert same_logger is logger
        assert not any(isinstance(handler, logging.FileHandler) for handler in logger.handlers)
        assert moved_file_handler.stream is None
        assert sum(type(handler) is logging.StreamHandler for handler in logger.handlers) == 1
    finally:
        _close_logger_handlers(logger)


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
            if "/parsed/" in obs_uri:
                path.write_text(
                    json.dumps({"text": "parsed text"}, ensure_ascii=False),
                    encoding="utf-8",
                )
            else:
                path.write_text("一、测试\n这是模拟原文内容。", encoding="utf-8")
            return str(path)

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

        def get_quality_reference_text(self) -> str:
            return "parsed text"

    def mock_quality_eval(
        annotate_result_path: str,
        raw_file_path: str,
        output_dir: str,
        fallback_reference_text: str = "",
    ):
        assert fallback_reference_text == "parsed text"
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


def test_whitespace_task_id_returns_400(tmp_path):
    main = load_operator_main(OPERATOR_DIR)
    result = main.run(_base_inputs(tmp_path, task_id="   "))
    assert result["code"] == 400
    assert "task_id" in result["msg"]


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
    task_dirs = list((tmp_path / "temp").glob("file-reconstructor-test_*"))
    assert len(task_dirs) == 1
    parsed_path = task_dirs[0] / "input" / "pass_doc.json"
    assert parsed_path.read_text(encoding="utf-8") == json.dumps(
        {"text": "parsed text"},
        ensure_ascii=False,
    )


def test_single_success_cleans_task_sandbox_when_not_retained(monkeypatch, tmp_path):
    main = load_operator_main(OPERATOR_DIR)
    _install_mock_runtime(monkeypatch, tmp_path)
    inputs = _base_inputs(tmp_path)
    inputs["obs_config"]["keep_temp_on_success"] = False

    result = main.run(inputs)

    assert result["code"] == 200
    assert list((tmp_path / "temp").glob("file-reconstructor-test_*")) == []


@pytest.mark.parametrize("keep_temp_on_failure, expected_count", [(True, 1), (False, 0)])
def test_single_failure_respects_temp_retention(monkeypatch, tmp_path, keep_temp_on_failure, expected_count):
    main = load_operator_main(OPERATOR_DIR)
    _install_mock_runtime(monkeypatch, tmp_path)
    gen_annotator = sys.modules["gen_annotator"]

    class FailingAnnotator:
        def __init__(self, original_file_path, parsed_file_str, result_dir):
            self.result_docx_path = str(Path(result_dir) / "unused.docx")

        def annotate(self):
            return False

    monkeypatch.setattr(gen_annotator, "FileAssetAnnotator", FailingAnnotator)
    inputs = _base_inputs(tmp_path)
    inputs["obs_config"]["keep_temp_on_failure"] = keep_temp_on_failure

    result = main.run(inputs)

    assert result["code"] == 500
    assert len(list((tmp_path / "temp").glob("file-reconstructor-test_*"))) == expected_count


@pytest.mark.parametrize(
    "task_id",
    [
        "../outside",
        r"..\outside",
        "nested/task",
        r"nested\task",
        "/absolute-task",
        r"C:\absolute-task",
        "task name",
    ],
)
def test_build_task_id_rejects_unsafe_explicit_value(task_id):
    load_operator_main(OPERATOR_DIR)
    gen_annotator = sys.modules["gen_annotator"]

    with pytest.raises(ValueError, match="invalid task_id"):
        gen_annotator.build_task_id("obs://bucket/raw/report.pdf", task_id)


def test_build_local_paths_creates_unique_marked_task_sandboxes(tmp_path):
    load_operator_main(OPERATOR_DIR)
    gen_annotator = sys.modules["gen_annotator"]

    first = gen_annotator.build_local_paths(
        str(tmp_path),
        "same-task",
        "obs://bucket/raw/report.pdf",
    )
    second = gen_annotator.build_local_paths(
        str(tmp_path),
        "same-task",
        "obs://bucket/raw/report.pdf",
    )

    assert first["task_root"] != second["task_root"]
    for paths in (first, second):
        task_root = Path(paths["task_root"])
        assert task_root.parent == tmp_path.resolve()
        assert task_root.name == paths["sandbox_name"]
        assert len(task_root.name) <= 50
        marker = json.loads((task_root / ".file_reconstructor_task").read_text(encoding="utf-8"))
        assert marker == {
            "task_id": "same-task",
            "run_id": paths["run_id"],
            "sandbox_name": paths["sandbox_name"],
        }


def test_sandbox_name_uses_prefix_hash_and_short_run_id():
    load_operator_main(OPERATOR_DIR)
    gen_annotator = sys.modules["gen_annotator"]
    common_prefix = "这是一个超过二十四个字符并且前缀完全相同的任务名称"
    first_task_id = f"{common_prefix}-甲"
    second_task_id = f"{common_prefix}-乙"
    run_id = "1234567890abcdefEXTRA"

    first = gen_annotator.build_sandbox_name(first_task_id, run_id)
    second = gen_annotator.build_sandbox_name(second_task_id, run_id)

    assert first.startswith(first_task_id[:24] + "_")
    assert first.endswith("_1234567890abcdef")
    assert first != second
    assert len(first) <= 50


def test_long_chinese_task_and_file_fit_minio_windows_temp_path(tmp_path):
    load_operator_main(OPERATOR_DIR)
    gen_annotator = sys.modules["gen_annotator"]
    task_id = "file_reconstruct_关于对XX县20XX年度反腐倡廉建设工作情况的考核报告_753548a741ce"
    raw_name = "关于对XX县20XX年度反腐倡廉建设工作情况的考核报告.docx"

    paths = gen_annotator.build_local_paths(
        str(tmp_path),
        task_id,
        f"obs://bucket/raw/{raw_name}",
    )

    assert gen_annotator.validate_minio_download_path(paths["raw_path"], path_limit=259) is None


def test_minio_windows_path_precheck_reports_clear_error(tmp_path):
    load_operator_main(OPERATOR_DIR)
    gen_annotator = sys.modules["gen_annotator"]
    oversized_path = tmp_path / ("x" * 120) / ("y" * 120 + ".pdf")

    with pytest.raises(ValueError, match="shorten temp_root or source file name"):
        gen_annotator.validate_minio_download_path(str(oversized_path), path_limit=259)


def test_cleanup_task_directory_removes_only_valid_task_sandbox(tmp_path):
    load_operator_main(OPERATOR_DIR)
    gen_annotator = sys.modules["gen_annotator"]
    paths = gen_annotator.build_local_paths(
        str(tmp_path),
        "cleanup-task",
        "obs://bucket/raw/report.pdf",
    )

    assert gen_annotator.cleanup_task_directory(paths) is True
    assert not Path(paths["task_root"]).exists()


def test_cleanup_task_directory_rejects_root_outside_and_unmarked_paths(tmp_path):
    load_operator_main(OPERATOR_DIR)
    gen_annotator = sys.modules["gen_annotator"]
    paths = gen_annotator.build_local_paths(
        str(tmp_path / "temp"),
        "cleanup-task",
        "obs://bucket/raw/report.pdf",
    )
    outside = tmp_path / "outside"
    outside.mkdir()
    unmarked = tmp_path / "temp" / paths["sandbox_name"]
    Path(paths["task_root"]).rename(unmarked)
    (unmarked / ".file_reconstructor_task").unlink()

    invalid_paths = (
        {**paths, "task_root": paths["temp_root"]},
        {**paths, "task_root": str(outside)},
        {**paths, "task_root": str(unmarked)},
    )
    for invalid in invalid_paths:
        assert gen_annotator.cleanup_task_directory(invalid) is False

    assert Path(paths["temp_root"]).exists()
    assert outside.exists()
    assert unmarked.exists()


def test_cleanup_task_directory_failure_is_non_fatal(monkeypatch, tmp_path):
    load_operator_main(OPERATOR_DIR)
    gen_annotator = sys.modules["gen_annotator"]
    paths = gen_annotator.build_local_paths(
        str(tmp_path),
        "cleanup-task",
        "obs://bucket/raw/report.pdf",
    )

    def fail_remove(_path):
        raise PermissionError("read-only")

    monkeypatch.setattr(gen_annotator.shutil, "rmtree", fail_remove)

    assert gen_annotator.cleanup_task_directory(paths) is False
    assert Path(paths["task_root"]).exists()


def test_cleanup_task_directory_rejects_tampered_marker(tmp_path):
    load_operator_main(OPERATOR_DIR)
    gen_annotator = sys.modules["gen_annotator"]
    paths = gen_annotator.build_local_paths(
        str(tmp_path),
        "cleanup-task",
        "obs://bucket/raw/report.pdf",
    )
    marker_path = Path(paths["task_root"]) / ".file_reconstructor_task"
    marker = json.loads(marker_path.read_text(encoding="utf-8"))
    marker["task_id"] = "another-task"
    marker_path.write_text(json.dumps(marker), encoding="utf-8")

    assert gen_annotator.cleanup_task_directory(paths) is False
    assert Path(paths["task_root"]).exists()


def test_build_local_paths_keeps_parsed_name_and_avoids_raw_collision(tmp_path):
    load_operator_main(OPERATOR_DIR)
    gen_annotator = sys.modules["gen_annotator"]

    jsonl_paths = gen_annotator.build_local_paths(
        str(tmp_path),
        "jsonl-task",
        "obs://bucket/raw/report.pdf",
        "obs://bucket/parsed/report.jsonl",
    )
    collision_paths = gen_annotator.build_local_paths(
        str(tmp_path),
        "collision-task",
        "obs://bucket/raw/report.json",
        "obs://bucket/parsed/report.json",
    )
    extensionless_paths = gen_annotator.build_local_paths(
        str(tmp_path),
        "extensionless-task",
        "obs://bucket/raw/report.pdf",
        "obs://bucket/parsed/report",
    )
    no_parsed_paths = gen_annotator.build_local_paths(
        str(tmp_path),
        "no-parsed-task",
        "obs://bucket/raw/report.pdf",
    )

    assert Path(jsonl_paths["parsed_path"]).name == "report.jsonl"
    assert Path(collision_paths["parsed_path"]).name == "parsed_report.json"
    assert Path(extensionless_paths["parsed_path"]).name == "report.json"
    assert no_parsed_paths["parsed_path"] == ""


def test_parsed_file_is_downloaded_and_read_without_reformatting(tmp_path):
    load_operator_main(OPERATOR_DIR)
    gen_annotator = sys.modules["gen_annotator"]
    parsed_raw = '{"type":"heading"}\n{"type":"paragraph","content":"正文"}\n'

    class Storage:
        def download_file(self, obs_uri, local_path):
            Path(local_path).write_text(parsed_raw, encoding="utf-8")
            return local_path

    parsed_path = tmp_path / "input" / "report.jsonl"
    parsed_path.parent.mkdir()
    result = gen_annotator.try_read_parsed_text(
        Storage(),
        "obs://bucket/parsed/report.jsonl",
        str(parsed_path),
    )

    assert result == {"parsed_raw": parsed_raw, "used_fallback_parsed": False}
    assert parsed_path.read_text(encoding="utf-8") == parsed_raw


def test_missing_parsed_object_keeps_empty_fallback(tmp_path):
    load_operator_main(OPERATOR_DIR)
    gen_annotator = sys.modules["gen_annotator"]

    class MissingObjectError(Exception):
        code = "NoSuchKey"

    class Storage:
        def download_file(self, obs_uri, local_path):
            raise MissingObjectError("missing")

    parsed_path = tmp_path / "input" / "missing.json"
    result = gen_annotator.try_read_parsed_text(
        Storage(),
        "obs://bucket/parsed/missing.json",
        str(parsed_path),
    )

    assert result == {"parsed_raw": "", "used_fallback_parsed": True}
    assert not parsed_path.exists()


def test_missing_parsed_uri_does_not_download(tmp_path):
    load_operator_main(OPERATOR_DIR)
    gen_annotator = sys.modules["gen_annotator"]

    class Storage:
        def download_file(self, obs_uri, local_path):
            raise AssertionError("download must not run without parsed_uri")

    result = gen_annotator.try_read_parsed_text(Storage(), "", "")

    assert result == {"parsed_raw": "", "used_fallback_parsed": True}


def test_non_utf8_parsed_file_raises_decode_error(tmp_path):
    load_operator_main(OPERATOR_DIR)
    gen_annotator = sys.modules["gen_annotator"]

    class Storage:
        def download_file(self, obs_uri, local_path):
            Path(local_path).write_bytes(b"\xff\xfe\x00")
            return local_path

    parsed_path = tmp_path / "input" / "invalid.json"
    parsed_path.parent.mkdir()

    try:
        gen_annotator.try_read_parsed_text(
            Storage(),
            "obs://bucket/parsed/invalid.json",
            str(parsed_path),
        )
    except UnicodeDecodeError:
        pass
    else:
        raise AssertionError("non-UTF-8 parsed files must fail explicitly")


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


def test_quality_eval_excel_sanitizes_illegal_xml_chars(tmp_path):
    load_operator_main(OPERATOR_DIR)
    quality_eval = sys.modules["reconstruct_quality_eval"]
    output_path = tmp_path / "chunks.xlsx"
    chunks = [
        {
            "content_no": "光大.pdf|一、ESG管理\x07",
            "content": "a\x07b\nc\td",
            "corpus": "x\x07y",
        }
    ]

    quality_eval.write_chunks_excel(output_path, chunks, content_limit=384, corpus_limit=1365, content_warning_limit=300)

    assert output_path.exists()
    assert output_path.stat().st_size > 0
    assert quality_eval.sanitize_excel_text("a\x07b\nc\td") == "ab\nc\td"


def test_quality_eval_only_writes_summary_report(monkeypatch, tmp_path):
    load_operator_main(OPERATOR_DIR)
    quality_eval = sys.modules["reconstruct_quality_eval"]
    annotate_path = tmp_path / "sample_annotate_result.json"
    raw_path = tmp_path / "sample.txt"
    output_dir = tmp_path / "output"
    annotate_path.write_text(
        json.dumps(
            [
                {"content": "年度报告", "level": "title"},
                {"content": "一、概述", "level": 1},
                {"content": "正文内容", "level": "para"},
            ],
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )
    raw_path.write_text("年度报告\n一、概述\n正文内容", encoding="utf-8")

    monkeypatch.setattr(
        quality_eval,
        "import_chunker",
        lambda: (lambda lines, file_name: [{"content": "\n".join(lines), "corpus": "|".join(lines), "content_no": "0"}]),
    )

    report = quality_eval.evaluate_reconstruct_quality(
        annotate_path,
        raw_path,
        output_dir,
        dict(quality_eval.RECONSTRUCT_QUALITY_EVAL_DEFAULTS),
    )

    assert Path(report["paths"]["report"]).exists()
    assert report["paths"]["chunks"] == ""
    assert report["paths"]["chunks_excel"] == ""
    assert report["paths"]["reconstructed_text"] == ""
    assert not list(output_dir.glob("*_chunks.json"))
    assert not list(output_dir.glob("*_chunks.xlsx"))
    assert not list(output_dir.glob("*_reconstructed.txt"))


def test_quality_eval_prefers_raw_text_over_fallback(monkeypatch, tmp_path):
    load_operator_main(OPERATOR_DIR)
    quality_eval = sys.modules["reconstruct_quality_eval"]
    annotate_path = tmp_path / "sample_annotate_result.json"
    raw_path = tmp_path / "sample.pdf"
    output_dir = tmp_path / "output"
    annotate_path.write_text(
        json.dumps([{"content": "原文内容", "level": "para"}], ensure_ascii=False),
        encoding="utf-8",
    )
    raw_path.write_bytes(b"%PDF-1.4")
    monkeypatch.setattr(quality_eval, "extract_raw_text", lambda _: "原文内容")
    monkeypatch.setattr(
        quality_eval,
        "import_chunker",
        lambda: (lambda lines, file_name: [{"content": "原文内容", "corpus": "原文内容", "content_no": "0"}]),
    )

    report = quality_eval.evaluate_reconstruct_quality(
        annotate_path,
        raw_path,
        output_dir,
        dict(quality_eval.RECONSTRUCT_QUALITY_EVAL_DEFAULTS),
        fallback_reference_text="平台解析内容",
    )

    assert report["reference_source"] == "raw_file"
    assert report["reference_text_length"] == len("原文内容")


def test_quality_eval_uses_parsed_text_when_scanned_pdf_is_empty(monkeypatch, tmp_path):
    load_operator_main(OPERATOR_DIR)
    quality_eval = sys.modules["reconstruct_quality_eval"]
    annotate_path = tmp_path / "sample_annotate_result.json"
    raw_path = tmp_path / "scanned.pdf"
    output_dir = tmp_path / "output"
    annotate_path.write_text(
        json.dumps([{"content": "平台解析内容", "level": "para"}], ensure_ascii=False),
        encoding="utf-8",
    )
    raw_path.write_bytes(b"%PDF-1.4")
    monkeypatch.setattr(quality_eval, "extract_raw_text", lambda _: "")
    monkeypatch.setattr(
        quality_eval,
        "import_chunker",
        lambda: (
            lambda lines, file_name: [
                {"content": "平台解析内容", "corpus": "平台解析内容", "content_no": "0"}
            ]
        ),
    )

    report = quality_eval.evaluate_reconstruct_quality(
        annotate_path,
        raw_path,
        output_dir,
        dict(quality_eval.RECONSTRUCT_QUALITY_EVAL_DEFAULTS),
        fallback_reference_text="平台解析内容",
    )

    assert report["reference_source"] == "parsed_text"
    assert report["reference_text_length"] == len("平台解析内容")
    assert report["similarity"] == 1.0


def test_quality_eval_reports_both_reference_sources_empty(monkeypatch, tmp_path):
    load_operator_main(OPERATOR_DIR)
    quality_eval = sys.modules["reconstruct_quality_eval"]
    annotate_path = tmp_path / "sample_annotate_result.json"
    raw_path = tmp_path / "scanned.pdf"
    annotate_path.write_text(
        json.dumps([{"content": "重构内容", "level": "para"}], ensure_ascii=False),
        encoding="utf-8",
    )
    raw_path.write_bytes(b"%PDF-1.4")
    monkeypatch.setattr(quality_eval, "extract_raw_text", lambda _: "")

    result = quality_eval.run_quality_eval_for_reconstruct(
        annotate_result_path=annotate_path,
        raw_file_path=raw_path,
        output_dir=tmp_path / "output",
        fallback_reference_text="",
    )

    assert result["success"] is False
    assert "raw file and parsed reference text are both empty" in result["error"]


def test_quality_reference_text_extracts_jsonl_items():
    load_operator_main(OPERATOR_DIR)
    gen_annotator = sys.modules["gen_annotator"]
    annotator = object.__new__(gen_annotator.FileAssetAnnotator)
    annotator.parsed_payload = [
        {
            "type": "heading",
            "attrs": {},
            "content": [{"type": "text", "text": "一、分析思路"}],
        },
        {
            "type": "paragraph",
            "attrs": {},
            "content": [{"type": "text", "text": "正文内容"}],
        },
    ]
    annotator.parsed_file_str = "不应直接使用的原始 JSONL"

    assert annotator.get_quality_reference_text() == "一、分析思路\n正文内容"


def test_quality_reference_text_rejects_malformed_json():
    load_operator_main(OPERATOR_DIR)
    gen_annotator = sys.modules["gen_annotator"]
    annotator = object.__new__(gen_annotator.FileAssetAnnotator)
    annotator.parsed_payload = None
    annotator.parsed_file_str = '{"type": "paragraph"'

    assert annotator.get_quality_reference_text() == ""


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


def test_service_override_maps_uid_and_gid_to_headers():
    load_operator_main(OPERATOR_DIR)
    gen_annotator = sys.modules["gen_annotator"]

    config = gen_annotator.apply_service_override(
        {"headers": {"X-Existing": "kept", "uid": "old-user", "gid": "old-flow"}},
        {
            "api_key": "Bearer token",
            "uid": "business-user-001",
            "gid": "global-flow-001",
            "headers": {
                "X-Custom": "custom",
                "uid": "header-user",
                "gid": "header-flow",
                "Content-Type": "text/plain",
            },
        },
    )

    assert config["headers"] == {
        "X-Existing": "kept",
        "Authorization": "Bearer token",
        "X-Custom": "custom",
        "uid": "business-user-001",
        "gid": "global-flow-001",
        "Content-Type": "application/json",
    }


def test_runtime_config_maps_uid_and_gid_for_llm_and_vl():
    load_operator_main(OPERATOR_DIR)
    gen_annotator = sys.modules["gen_annotator"]

    config = gen_annotator.build_runtime_config(
        {},
        {
            "llm_service": {"uid": "llm-user", "gid": "shared-flow"},
            "vl_service": {
                "uid": "vl-user",
                "gid": "shared-flow",
                "timeout": "120",
                "max_concurrency": "3",
                "full_pdf_timeout": "1800",
            },
        },
        {},
    )

    assert config["llm"]["headers"]["uid"] == "llm-user"
    assert config["llm"]["headers"]["gid"] == "shared-flow"
    assert config["llm"]["headers"]["Content-Type"] == "application/json"
    assert config["vl"]["headers"]["uid"] == "vl-user"
    assert config["vl"]["headers"]["gid"] == "shared-flow"
    assert config["vl"]["headers"]["Content-Type"] == "application/json"
    assert config["vl"]["timeout"] == "120"
    assert config["vl"]["max_concurrency"] == "3"
    assert config["vl"]["full_pdf_timeout"] == "1800"


def test_operator_yml_declares_uid_and_gid_for_llm_and_vl():
    schema = yaml.safe_load((OPERATOR_DIR / "operator.yml").read_text(encoding="utf-8"))
    params = {item["param_id"]: item for item in schema["input_params"]}

    for service_name in ("llm_service", "vl_service"):
        fields = {item["param_id"]: item for item in params[service_name]["items"]}
        assert fields["uid"]["required"] is True
        assert fields["gid"]["required"] is True

    vl_fields = {item["param_id"]: item for item in params["vl_service"]["items"]}
    assert vl_fields["timeout"]["default_value"] == "120"
    assert vl_fields["max_concurrency"]["default_value"] == "3"
    assert vl_fields["full_pdf_timeout"]["default_value"] == "1800"


def _dummy_annotator(gen_annotator, tmp_path: Path):
    annotator = gen_annotator.FileAssetAnnotator.__new__(gen_annotator.FileAssetAnnotator)
    annotator.doc_uuid = "test-doc"
    annotator.file_name = "test_file"
    annotator.parsed_payload = None
    annotator.parsed_file_str = ""
    annotator.original_file_path = str(tmp_path / "test_file.pdf")
    annotator.work_dir = str(tmp_path)
    annotator.vl_diagnostics_path = str(tmp_path / "test_file_vl_diagnostics.json")
    annotator.pdf_layout_blocks_path = str(tmp_path / "test_file_pdf_layout_blocks.json")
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


def _make_pdf(path: Path, page_count: int = 4) -> Path:
    annotator_remote = sys.modules["annotator_remote"]
    doc = annotator_remote.fitz.open()
    try:
        for index in range(page_count):
            page = doc.new_page()
            page.insert_text((72, 72), f"page {index + 1}")
        doc.save(str(path))
    finally:
        doc.close()
    return path


def test_render_pdf_pages_can_limit_page_numbers(tmp_path):
    load_operator_main(OPERATOR_DIR)
    annotator_remote = sys.modules["annotator_remote"]
    pdf_path = _make_pdf(tmp_path / "pages.pdf", page_count=4)

    pages = annotator_remote.render_pdf_pages(str(pdf_path), page_numbers=[2, 4, 99])

    assert [item["page_number"] for item in pages] == [2, 4]
    assert all(str(item["image_url"]).startswith("data:image/png;base64,") for item in pages)


def test_vl_bad_json_retry_success(monkeypatch, tmp_path):
    load_operator_main(OPERATOR_DIR)
    gen_annotator = sys.modules["gen_annotator"]
    annotator = _dummy_annotator(gen_annotator, tmp_path)
    calls = [
        _MockVlResponse('{"content_blocks": [{"text": "bad"}'),
        _MockVlResponse(json.dumps({"content_blocks": [{"kind": "paragraph", "text": "ok"}]})),
    ]

    def mock_post_json_once(endpoint, payload, headers, timeout):
        return calls.pop(0)

    monkeypatch.setattr(gen_annotator, "post_json_once", mock_post_json_once)
    diagnostics: list[dict[str, Any]] = []

    page = {"page_number": 1, "image_url": "data:image/png;base64,test"}
    result = annotator.parse_single_vl_page("mock.pdf", page, "mock", {}, 1, "model", diagnostics)

    assert result["content_blocks"] == [{"kind": "paragraph", "text": "ok"}]
    assert len(diagnostics) == 1
    assert diagnostics[0]["page_number"] == 1
    assert diagnostics[0]["attempts"] == 2
    assert diagnostics[0]["status"] == "success"


def test_vl_bad_json_fallback_to_pdf_text(monkeypatch, tmp_path):
    load_operator_main(OPERATOR_DIR)
    gen_annotator = sys.modules["gen_annotator"]
    annotator = _dummy_annotator(gen_annotator, tmp_path)

    monkeypatch.setattr(
        gen_annotator,
        "post_json_once",
        lambda endpoint, payload, headers, timeout: _MockVlResponse('{"content_blocks": [{"text": "bad"}'),
    )
    monkeypatch.setattr(
        gen_annotator,
        "render_pdf_pages",
        lambda pdf_path, page_numbers=None: [{"page_number": 2, "image_url": "data:image/png;base64,test"}],
    )
    monkeypatch.setattr(annotator, "extract_pdf_page_text", lambda pdf_path, page_number: "fallback text")

    page_results = annotator.parse_pages_with_vl("mock.pdf", page_numbers=[2])

    assert page_results == [{
        "page_number": 2,
        "title_candidates": [],
        "content_blocks": [{"kind": "paragraph", "text": "fallback text"}],
    }]
    diagnostics = json.loads(Path(annotator.vl_diagnostics_path).read_text(encoding="utf-8"))
    assert len(diagnostics) == 1
    assert diagnostics[-1]["fallback_action"] == "pdf_text_fallback"


def test_parse_pages_with_vl_can_limit_page_numbers(monkeypatch, tmp_path):
    load_operator_main(OPERATOR_DIR)
    gen_annotator = sys.modules["gen_annotator"]
    annotator = _dummy_annotator(gen_annotator, tmp_path)
    captured: list[list[int] | None] = []

    def mock_render_pdf_pages(pdf_path, page_numbers=None):
        captured.append(page_numbers)
        return [{"page_number": 3, "image_url": "data:image/png;base64,test"}]

    monkeypatch.setattr(gen_annotator, "render_pdf_pages", mock_render_pdf_pages)
    monkeypatch.setattr(
        annotator,
        "parse_single_vl_page",
        lambda pdf_path, page, endpoint, headers, timeout, model, diagnostics: {
            "page_number": page["page_number"],
            "title_candidates": [],
            "content_blocks": [{"kind": "paragraph", "text": "ok"}],
        },
    )

    page_results = annotator.parse_pages_with_vl("mock.pdf", page_numbers=[3])

    assert captured == [[3]]
    assert [item["page_number"] for item in page_results] == [3]


def test_vl_bad_json_skip_empty_page(monkeypatch, tmp_path):
    load_operator_main(OPERATOR_DIR)
    gen_annotator = sys.modules["gen_annotator"]
    annotator = _dummy_annotator(gen_annotator, tmp_path)

    monkeypatch.setattr(
        gen_annotator,
        "post_json_once",
        lambda endpoint, payload, headers, timeout: _MockVlResponse('{"content_blocks": [{"text": "bad"}'),
    )
    monkeypatch.setattr(annotator, "extract_pdf_page_text", lambda pdf_path, page_number: "")

    page = {"page_number": 3, "image_url": "data:image/png;base64,test"}
    diagnostics: list[dict[str, Any]] = []
    result = annotator.parse_single_vl_page("mock.pdf", page, "mock", {}, 1, "model", diagnostics)

    assert result == {"page_number": 3, "title_candidates": [], "content_blocks": []}
    assert diagnostics[-1]["fallback_action"] == "skip_empty_page"


def test_vl_http_400_does_not_retry(monkeypatch, tmp_path):
    load_operator_main(OPERATOR_DIR)
    gen_annotator = sys.modules["gen_annotator"]
    annotator_remote = sys.modules["annotator_remote"]
    annotator = _dummy_annotator(gen_annotator, tmp_path)
    calls: list[int] = []
    response = annotator_remote.requests.Response()
    response.status_code = 400
    error = annotator_remote.requests.HTTPError("bad request", response=response)

    def fail_once(endpoint, payload, headers, timeout):
        calls.append(1)
        raise error

    monkeypatch.setattr(gen_annotator, "post_json_once", fail_once)
    monkeypatch.setattr(annotator, "extract_pdf_page_text", lambda pdf_path, page_number: "")
    diagnostics: list[dict[str, Any]] = []

    annotator.parse_single_vl_page(
        "mock.pdf",
        {"page_number": 1, "image_url": "data:image/png;base64,test"},
        "mock",
        {},
        120,
        "model",
        diagnostics,
    )

    assert len(calls) == 1
    assert diagnostics[0]["attempts"] == 1
    assert diagnostics[0]["status"] == "failed"


def test_full_vl_renders_pages_in_concurrency_sized_batches(monkeypatch, tmp_path):
    load_operator_main(OPERATOR_DIR)
    gen_annotator = sys.modules["gen_annotator"]
    annotator = _dummy_annotator(gen_annotator, tmp_path)
    rendered_batches: list[list[int]] = []
    config = {"timeout": 120, "max_concurrency": 3, "full_pdf_timeout": 1800}
    annotator.get_config_int = lambda section, key: config[key]

    monkeypatch.setattr(gen_annotator, "get_pdf_page_count", lambda pdf_path: 7)

    def mock_render(pdf_path, page_numbers=None):
        rendered_batches.append(list(page_numbers or []))
        return [
            {"page_number": page_number, "image_url": "data:image/png;base64,test"}
            for page_number in page_numbers or []
        ]

    def mock_parse_batch(page_images, max_concurrency, parse_page):
        results = [
            {"page_number": page["page_number"], "title_candidates": [], "content_blocks": []}
            for page in reversed(page_images)
        ]
        diagnostics = [
            {"page_number": page["page_number"], "status": "success"}
            for page in page_images
        ]
        return results, diagnostics

    monkeypatch.setattr(gen_annotator, "render_pdf_pages", mock_render)
    monkeypatch.setattr(gen_annotator, "run_page_batch", mock_parse_batch)

    results = annotator.parse_pages_with_vl("mock.pdf")

    assert rendered_batches == [[1, 2, 3], [4, 5, 6], [7]]
    assert [item["page_number"] for item in results] == list(range(1, 8))


def test_vl_page_batch_limits_concurrency_and_preserves_order(monkeypatch, tmp_path):
    import threading
    import time

    load_operator_main(OPERATOR_DIR)
    annotator_remote = sys.modules["annotator_remote"]
    lock = threading.Lock()
    active = 0
    max_active = 0

    def mock_parse_page(page):
        nonlocal active, max_active
        diagnostics: list[dict[str, Any]] = []
        with lock:
            active += 1
            max_active = max(max_active, active)
        time.sleep(0.02)
        with lock:
            active -= 1
        diagnostics.append({"page_number": page["page_number"], "status": "success"})
        result = {"page_number": page["page_number"], "title_candidates": [], "content_blocks": []}
        return result, diagnostics
    page_images = [
        {"page_number": page_number, "image_url": "data:image/png;base64,test"}
        for page_number in [5, 4, 3, 2, 1]
    ]

    results, diagnostics = annotator_remote.run_page_batch(page_images, 3, mock_parse_page)

    assert 1 < max_active <= 3
    assert [item["page_number"] for item in results] == [1, 2, 3, 4, 5]
    assert [item["page_number"] for item in diagnostics] == [1, 2, 3, 4, 5]


def test_full_vl_stops_new_batches_after_time_budget(monkeypatch, tmp_path):
    load_operator_main(OPERATOR_DIR)
    gen_annotator = sys.modules["gen_annotator"]
    annotator = _dummy_annotator(gen_annotator, tmp_path)
    config = {"timeout": 120, "max_concurrency": 2, "full_pdf_timeout": 1800}
    annotator.get_config_int = lambda section, key: config[key]
    clock_values = iter([0.0, 0.0, 1900.0, 1900.0])

    monkeypatch.setattr(gen_annotator, "get_pdf_page_count", lambda pdf_path: 5)
    monkeypatch.setattr(gen_annotator.time, "monotonic", lambda: next(clock_values, 1900.0))
    monkeypatch.setattr(
        gen_annotator,
        "render_pdf_pages",
        lambda pdf_path, page_numbers=None: [
            {"page_number": page_number, "image_url": "data:image/png;base64,test"}
            for page_number in page_numbers or []
        ],
    )
    monkeypatch.setattr(
        gen_annotator,
        "run_page_batch",
        lambda page_images, max_concurrency, parse_page: (
            [
                {"page_number": page["page_number"], "title_candidates": [], "content_blocks": []}
                for page in page_images
            ],
            [{"page_number": page["page_number"], "status": "success"} for page in page_images],
        ),
    )
    monkeypatch.setattr(
        annotator,
        "extract_pdf_page_text",
        lambda pdf_path, page_number: f"fallback page {page_number}",
    )

    results = annotator.parse_pages_with_vl("mock.pdf")
    diagnostics = json.loads(Path(annotator.vl_diagnostics_path).read_text(encoding="utf-8"))

    assert [item["page_number"] for item in results] == [1, 2, 3, 4, 5]
    budget_pages = [item["page_number"] for item in diagnostics if item.get("status") == "budget_exceeded"]
    assert budget_pages == [3, 4, 5]
    assert all(item["fallback_action"] == "full_pdf_budget_exceeded" for item in diagnostics if item.get("status") == "budget_exceeded")


def test_vl_extended_kinds_keep_informative_blocks_and_ignore_decoration(tmp_path):
    load_operator_main(OPERATOR_DIR)
    gen_annotator = sys.modules["gen_annotator"]
    annotator = _dummy_annotator(gen_annotator, tmp_path)
    page_results = [{
        "page_number": 1,
        "title_candidates": [],
        "content_blocks": [
            {"kind": "header", "text": "页眉"},
            {"kind": "decoration", "text": "装饰性背景"},
            {"kind": "table_text", "text": "| 指标 | 数值 |\n|---|---|\n| 绿色贷款 | 455亿元 |"},
            {"kind": "figure_caption", "text": "图1：绿色金融业务结构"},
            {"kind": "figure_text", "text": "图表显示绿色金融规模持续增长。"},
            {"kind": "footer", "text": "12"},
        ],
    }]

    text = annotator.build_text_from_vl_pages(page_results)

    assert "页眉" not in text
    assert "装饰性背景" not in text
    assert "12" not in text
    assert "| 指标 | 数值 |" in text
    assert "图1：绿色金融业务结构" in text
    assert "绿色金融规模持续增长" in text


def test_pdf_text_strategy_does_not_call_local_vl_for_clean_pages(monkeypatch, tmp_path):
    load_operator_main(OPERATOR_DIR)
    gen_annotator = sys.modules["gen_annotator"]
    annotator = _dummy_annotator(gen_annotator, tmp_path)
    text = _usable_pdf_text()
    structured_lines = [
        {"text": "一、概述", "kind": "title", "page_number": 1},
        *[
            {"text": f"这是第{i}段完整正文内容，用来形成稳定页面文本。", "kind": "body", "page_number": 1}
            for i in range(30)
        ],
    ]
    received: list[list[dict[str, Any]]] = []

    monkeypatch.setattr(annotator, "detect_file_type", lambda path: "pdf")
    monkeypatch.setattr(
        annotator,
        "extract_title_candidates_from_text",
        lambda structured_lines=None: [{"title": "一、概述", "page_number": 1}],
    )
    monkeypatch.setattr(
        annotator,
        "parse_pages_with_vl",
        lambda path, page_numbers=None: (_ for _ in ()).throw(AssertionError("local VL should not run")),
    )
    monkeypatch.setattr(
        annotator,
        "run_text_or_candidate_strategy",
        lambda candidates, structured_lines=None: received.append(candidates) or True,
    )

    assert annotator.run_pdf_text_strategy(text, "jsonl_layout", structured_lines=structured_lines) is True
    assert received == [[{"title": "一、概述", "page_number": 1}]]


def test_pdf_text_strategy_appends_local_vl_candidates(monkeypatch, tmp_path):
    load_operator_main(OPERATOR_DIR)
    gen_annotator = sys.modules["gen_annotator"]
    annotator = _dummy_annotator(gen_annotator, tmp_path)
    text = _usable_pdf_text()
    structured_lines = [
        {"text": "一、概述", "kind": "title", "page_number": 1},
        {"text": "短", "kind": "body", "page_number": 2},
        {"text": "455.58亿元", "kind": "body", "page_number": 2},
        {"text": "图表", "kind": "figure_text", "page_number": 2},
    ]
    page_results = [{
        "page_number": 2,
        "title_candidates": [{"title": "图表补充标题", "level_hint": 2}],
        "content_blocks": [{"kind": "figure_caption", "text": "图1：补充说明"}],
    }]
    received: list[list[dict[str, Any]]] = []
    requested_pages: list[list[int] | None] = []

    monkeypatch.setattr(annotator, "detect_file_type", lambda path: "pdf")
    monkeypatch.setattr(
        annotator,
        "extract_title_candidates_from_text",
        lambda structured_lines=None: [{"title": "一、概述", "page_number": 1}],
    )

    def mock_parse_pages_with_vl(path, page_numbers=None):
        requested_pages.append(page_numbers)
        return page_results

    monkeypatch.setattr(annotator, "parse_pages_with_vl", mock_parse_pages_with_vl)
    monkeypatch.setattr(
        annotator,
        "run_text_or_candidate_strategy",
        lambda candidates, structured_lines=None: received.append(candidates) or True,
    )

    assert annotator.run_pdf_text_strategy(text, "jsonl_layout", structured_lines=structured_lines) is True
    assert requested_pages == [[2]]
    assert [item["title"] for item in received[0]] == ["一、概述", "图表补充标题"]


def test_vl_enrichment_filters_noise_and_keeps_informative_blocks(tmp_path):
    load_operator_main(OPERATOR_DIR)
    vl_enrichment = sys.modules["vl_enrichment"]
    candidates = [
        {"title": "绿色租赁", "source_type": "vl_page", "page_number": 31},
        {"title": "截至 2024 年末", "source_type": "vl_page", "page_number": 31},
        {"title": "长春分行", "source_type": "vl_page", "page_number": 36},
    ]
    page = {
        "page_number": 31,
        "content_blocks": [
            {"kind": "header", "text": "页眉"},
            {"kind": "decoration", "text": "装饰"},
            {"kind": "table_text", "text": "| 指标 | 数值 |"},
            {"kind": "figure_caption", "text": "图1：绿色租赁项目"},
        ],
    }

    filtered = vl_enrichment.filter_vl_candidates(candidates)
    lines = vl_enrichment.vl_page_to_structured_lines(page)

    assert [item["title"] for item in filtered] == ["绿色租赁"]
    assert [item["text"] for item in lines] == ["| 指标 | 数值 |", "图1：绿色租赁项目"]


def test_llm_candidate_filter_reserves_high_quality_vl_page(tmp_path):
    load_operator_main(OPERATOR_DIR)
    gen_annotator = sys.modules["gen_annotator"]
    annotator = _dummy_annotator(gen_annotator, tmp_path)
    candidates = [
        {
            "title": f"强视觉标题{i}",
            "source_type": "pdf_layout_visual",
            "visual_heading_score": 5.0,
            "font_size_max": 18,
            "rule_level": 2,
        }
        for i in range(320)
    ]
    candidates.extend([
        {"title": "绿色租赁", "source_type": "vl_page", "page_number": 31, "rule_level": 2},
        {"title": "截至 2024 年末", "source_type": "vl_page", "page_number": 31, "rule_level": 2},
        {"title": "长春分行", "source_type": "vl_page", "page_number": 36, "rule_level": 3},
    ])

    selected = annotator.prepare_llm_candidates(candidates)
    selected_titles = [item["title"] for item in selected]

    assert len(selected) == gen_annotator.LLM_CANDIDATE_LIMIT
    assert "绿色租赁" in selected_titles
    assert "截至 2024 年末" not in selected_titles
    assert "长春分行" not in selected_titles


def test_vl_candidates_get_document_order_sort_index(tmp_path):
    load_operator_main(OPERATOR_DIR)
    vl_enrichment = sys.modules["vl_enrichment"]
    title_pipeline = sys.modules["title_pipeline"]
    candidates = [
        {"title": "Page 31 Anchor", "source_type": "pdf_layout_visual", "page_number": 31, "sort_index": 427, "visual_heading_score": 5.0},
        {"title": "Social Part", "source_type": "pdf_layout_visual", "page_number": 35, "sort_index": 485, "visual_heading_score": 6.5},
    ]
    candidates.extend([
        {
            "title": f"Layout Heading {i}",
            "source_type": "pdf_layout_visual",
            "page_number": 100 + i,
            "sort_index": 1000 + i,
            "visual_heading_score": 5.0,
        }
        for i in range(320)
    ])
    merged, added = vl_enrichment.merge_vl_candidates(
        candidates,
        [{"title": "Green Lease", "source_type": "vl_page", "page_number": 31, "rule_level": 2}],
    )

    selected = title_pipeline.prepare_llm_candidates(merged)
    selected_titles = [item["title"] for item in selected]

    assert added == 1
    assert selected_titles.index("Green Lease") < selected_titles.index("Social Part")


def test_llm_candidate_filter_limits_reserved_vl_page(tmp_path):
    load_operator_main(OPERATOR_DIR)
    gen_annotator = sys.modules["gen_annotator"]
    annotator = _dummy_annotator(gen_annotator, tmp_path)
    candidates = [
        {
            "title": f"Layout Heading {i}",
            "source_type": "pdf_layout_visual",
            "visual_heading_score": 5.0,
            "font_size_max": 18,
            "rule_level": 2,
            "sort_index": i,
        }
        for i in range(320)
    ]
    candidates.extend([
        {"title": f"VL Heading {i}", "source_type": "vl_page", "page_number": 10, "rule_level": 2, "sort_index": 1000 + i}
        for i in range(8)
    ])

    selected = annotator.prepare_llm_candidates(candidates)
    selected_vl_count = sum(1 for item in selected if item.get("source_type") == "vl_page")

    assert selected_vl_count <= 3


def test_llm_candidate_filter_deduplicates_below_previous_trigger(tmp_path):
    load_operator_main(OPERATOR_DIR)
    title_pipeline = sys.modules["title_pipeline"]
    candidates = [
        {"title": "一、概述", "source_type": "text", "rule_level": 1},
        {"title": "一、概述", "source_type": "text", "rule_level": 1},
        {"title": "二、范围", "source_type": "text", "rule_level": 1},
    ]

    selected = title_pipeline.prepare_llm_candidates(candidates)

    assert [item["title"] for item in selected] == ["一、概述", "二、范围"]


def test_llm_candidate_filter_caps_candidates_below_previous_trigger(tmp_path):
    load_operator_main(OPERATOR_DIR)
    title_pipeline = sys.modules["title_pipeline"]
    candidates = [
        {
            "title": f"{index + 1}. 标题{index + 1}",
            "source_type": "text",
            "rule_level": 1,
            "sort_index": index,
        }
        for index in range(200)
    ]

    selected = title_pipeline.prepare_llm_candidates(candidates)

    assert len(selected) == title_pipeline.LLM_CANDIDATE_LIMIT


def test_llm_limits_are_reduced_for_prompt_size():
    load_operator_main(OPERATOR_DIR)
    title_pipeline = sys.modules["title_pipeline"]

    assert title_pipeline.LLM_CANDIDATE_LIMIT == 100
    assert title_pipeline.LLM_CONTEXT_LIMIT == 50


def test_llm_messages_omit_redundant_neighbor_fields(tmp_path):
    load_operator_main(OPERATOR_DIR)
    gen_annotator = sys.modules["gen_annotator"]
    annotator = _dummy_annotator(gen_annotator, tmp_path)
    messages = annotator.build_llm_messages([
        {
            "title": "标题一",
            "rule_level": 1,
            "context_before": "前" * 80,
            "context_after": "后" * 80,
        },
        {"title": "标题二", "rule_level": 2},
    ])

    prompt = messages[1]["content"]
    for field in (
        "prev_title",
        "next_title",
        "prev_level_hint",
        "next_level_hint",
        "prev_layout_level_hint",
        "next_layout_level_hint",
    ):
        assert field not in prompt
    assert "前" * 50 + "..." in prompt
    assert "后" * 50 + "..." in prompt


def _strong_layout_candidate(title, page, sort_index):
    return {
        "title": title,
        "source_type": "pdf_layout_semantic_heading",
        "jsonl_type": "heading",
        "visual_heading_score": 6.5,
        "font_size_max": 16,
        "page_number": page,
        "logical_page": 0,
        "sort_index": sort_index,
        "rule_level": 0,
    }


def test_section_scope_anchors_bound_internal_headings_through_document_end():
    load_operator_main(OPERATOR_DIR)
    title_pipeline = sys.modules["title_pipeline"]
    candidates = [
        _strong_layout_candidate("报告说明", 1, 10),
        _strong_layout_candidate("治理篇", 10, 100),
        _strong_layout_candidate("监事会运作", 11, 110),
        _strong_layout_candidate("环境篇", 20, 200),
        _strong_layout_candidate("推动低碳运营", 21, 210),
        _strong_layout_candidate("社会篇", 30, 300),
        _strong_layout_candidate("携手员工共同成长", 31, 310),
    ]

    enriched = title_pipeline.apply_section_scope_hints(candidates)
    scopes = {item["title"]: item["section_scope_hint"] for item in enriched}

    assert scopes["报告说明"] == "main"
    assert scopes["治理篇"] == "main"
    assert scopes["环境篇"] == "main"
    assert scopes["社会篇"] == "main"
    assert scopes["监事会运作"] == "local"
    assert scopes["推动低碳运营"] == "local"
    assert scopes["携手员工共同成长"] == "local"


def test_section_scope_without_anchors_keeps_page_start_main_behavior():
    load_operator_main(OPERATOR_DIR)
    title_pipeline = sys.modules["title_pipeline"]
    candidates = [
        _strong_layout_candidate("报告说明", 1, 10),
        _strong_layout_candidate("领导致辞", 2, 20),
        _strong_layout_candidate("关于我们", 3, 30),
    ]

    enriched = title_pipeline.apply_section_scope_hints(candidates)

    assert [item["section_scope_hint"] for item in enriched] == ["main", "main", "main"]


def test_section_scope_uses_physical_page_not_logical_page_for_main():
    load_operator_main(OPERATOR_DIR)
    title_pipeline = sys.modules["title_pipeline"]
    first = _strong_layout_candidate("董事长致辞", 6, 44)
    second = _strong_layout_candidate("行长致辞", 6, 51)
    second["logical_page"] = 1

    enriched = title_pipeline.apply_section_scope_hints([first, second])

    assert enriched[0]["section_scope_hint"] == "main"
    assert enriched[1]["section_scope_hint"] == ""


def test_vl_enrichment_replaces_hit_page_with_valid_blocks(tmp_path):
    load_operator_main(OPERATOR_DIR)
    vl_enrichment = sys.modules["vl_enrichment"]
    structured_lines = [
        {"text": "old page 1 body", "kind": "body", "page_number": 1},
        {"text": "old page 1 table noise", "kind": "body", "page_number": 1},
        {"text": "page 2 body", "kind": "body", "page_number": 2},
    ]
    page_results = [{
        "page_number": 1,
        "content_blocks": [
            {"kind": "header", "text": "header"},
            {"kind": "title", "text": "VL Page Title"},
            {"kind": "table_text", "text": "| A | B |"},
            {"kind": "figure_caption", "text": "Figure source"},
            {"kind": "decoration", "text": "decor"},
        ],
    }]

    output, replaced_count = vl_enrichment.supplement_short_pages_with_vl(structured_lines, page_results)
    output_texts = [item["text"] for item in output]

    assert replaced_count == 1
    assert "old page 1 body" not in output_texts
    assert output_texts[:3] == ["VL Page Title", "| A | B |", "Figure source"]
    assert "page 2 body" in output_texts


def test_vl_enrichment_keeps_page_when_vl_has_no_effective_blocks(tmp_path):
    load_operator_main(OPERATOR_DIR)
    vl_enrichment = sys.modules["vl_enrichment"]
    structured_lines = [{"text": "old page 1 body", "kind": "body", "page_number": 1}]
    page_results = [{
        "page_number": 1,
        "content_blocks": [
            {"kind": "header", "text": "header"},
            {"kind": "footer", "text": "footer"},
            {"kind": "decoration", "text": "decor"},
        ],
    }]

    output, replaced_count = vl_enrichment.supplement_short_pages_with_vl(structured_lines, page_results)

    assert replaced_count == 0
    assert output == structured_lines


def _usable_pdf_text() -> str:
    return "一、概述\n" + "\n".join([f"这是第{i}段用于测试的PDF正文内容。" for i in range(80)])


def test_pdf_fallback_prefers_parsed_text_without_vl(monkeypatch, tmp_path):
    load_operator_main(OPERATOR_DIR)
    gen_annotator = sys.modules["gen_annotator"]
    annotator = _dummy_annotator(gen_annotator, tmp_path)
    annotator.parsed_file_str = _usable_pdf_text()
    calls: list[str] = []

    monkeypatch.setattr(annotator, "detect_file_type", lambda path: "pdf")
    monkeypatch.setattr(annotator, "is_complex_pdf_layout", lambda path: False)
    monkeypatch.setattr(annotator, "extract_title_candidates_from_text", lambda structured_lines=None: [{"title": "一、概述"}])
    monkeypatch.setattr(annotator, "extract_pdf_text", lambda path: (_ for _ in ()).throw(AssertionError("PyMuPDF should not run")))
    monkeypatch.setattr(annotator, "parse_pages_with_vl", lambda path: (_ for _ in ()).throw(AssertionError("VL should not run")))
    monkeypatch.setattr(annotator, "run_text_or_candidate_strategy", lambda candidates, structured_lines=None: calls.append("text") or True)

    assert annotator.fallback_strategy() is True
    assert calls == ["text"]


def test_pdf_fallback_uses_pymupdf_text_without_vl(monkeypatch, tmp_path):
    load_operator_main(OPERATOR_DIR)
    gen_annotator = sys.modules["gen_annotator"]
    annotator = _dummy_annotator(gen_annotator, tmp_path)
    calls: list[str] = []

    monkeypatch.setattr(annotator, "detect_file_type", lambda path: "pdf")
    monkeypatch.setattr(annotator, "is_complex_pdf_layout", lambda path: False)
    monkeypatch.setattr(annotator, "extract_pdf_text", lambda path: _usable_pdf_text())
    monkeypatch.setattr(annotator, "extract_title_candidates_from_text", lambda structured_lines=None: [{"title": "一、概述"}, {"title": "二、正文"}])
    monkeypatch.setattr(annotator, "parse_pages_with_vl", lambda path: (_ for _ in ()).throw(AssertionError("VL should not run")))
    monkeypatch.setattr(annotator, "run_text_or_candidate_strategy", lambda candidates, structured_lines=None: calls.append(annotator.parsed_file_str) or True)

    assert annotator.fallback_strategy() is True
    assert calls and "一、概述" in calls[0]


def test_pdf_fallback_uses_vl_when_text_unavailable(monkeypatch, tmp_path):
    load_operator_main(OPERATOR_DIR)
    gen_annotator = sys.modules["gen_annotator"]
    annotator = _dummy_annotator(gen_annotator, tmp_path)
    page_results = [{
        "page_number": 1,
        "title_candidates": [{"title": "一、VL标题", "level_hint": 1}],
        "content_blocks": [{"kind": "paragraph", "text": "一、VL标题\nVL正文"}],
    }]
    calls: list[str] = []

    monkeypatch.setattr(annotator, "detect_file_type", lambda path: "pdf")
    monkeypatch.setattr(annotator, "is_complex_pdf_layout", lambda path: False)
    monkeypatch.setattr(annotator, "extract_pdf_text", lambda path: "")
    monkeypatch.setattr(annotator, "parse_pages_with_vl", lambda path: calls.append("vl") or page_results)
    monkeypatch.setattr(annotator, "extract_title_candidates_from_vl_pages", lambda pages: [{"title": "一、VL标题"}])
    monkeypatch.setattr(annotator, "run_text_or_candidate_strategy", lambda candidates, structured_lines=None: True)

    assert annotator.fallback_strategy() is True
    assert calls == ["vl"]
    assert annotator.parsed_payload == page_results
    assert "VL正文" in annotator.parsed_file_str


def test_docx_fallback_uses_native_text_with_native_candidates(tmp_path):
    load_operator_main(OPERATOR_DIR)
    gen_annotator = sys.modules["gen_annotator"]
    docx_path = tmp_path / "report.docx"
    doc = Document()
    doc.add_paragraph("一、基本情况")
    doc.add_paragraph("这是正文内容。")
    doc.save(docx_path)

    annotator = _dummy_annotator(gen_annotator, tmp_path)
    annotator.original_file_path = str(docx_path)
    annotator.working_docx_path = str(docx_path)
    annotator.parsed_payload = None
    annotator.parsed_file_str = ""
    annotator.candidates_path = str(tmp_path / "report_title_candidates.json")
    captured = {}

    def capture_strategy(candidates, structured_lines=None):
        captured["parsed_file_str"] = annotator.parsed_file_str
        captured["candidate_titles"] = [item["title"] for item in candidates]
        captured["structured_lines"] = structured_lines
        return True

    annotator.run_text_or_candidate_strategy = capture_strategy

    assert annotator.fallback_strategy() is True
    assert captured["parsed_file_str"] == "一、基本情况\n这是正文内容。"
    assert captured["candidate_titles"] == ["一、基本情况"]
    assert [item["text"] for item in captured["structured_lines"]] == ["一、基本情况", "这是正文内容。"]


def test_docx_pipeline_merges_unique_jsonl_heading_without_duplicate(tmp_path):
    load_operator_main(OPERATOR_DIR)
    docx_pipeline = sys.modules["docx_pipeline"]
    docx_path = tmp_path / "report.docx"
    doc = Document()
    doc.add_paragraph("一、基本情况")
    doc.add_paragraph("这是正文内容。")
    doc.add_paragraph("风险管理")
    doc.add_paragraph("风险管理相关正文。")
    doc.save(docx_path)

    paragraphs = docx_pipeline.extract_docx_paragraphs(str(docx_path))
    native_candidates = docx_pipeline.build_native_title_candidates(paragraphs)
    jsonl_candidates = [
        {"title": "一、基本情况", "source_type": "jsonl_heading", "jsonl_level": 3},
        {"title": "风险管理", "source_type": "jsonl_heading", "jsonl_level": 3},
    ]

    merged, stats = docx_pipeline.merge_jsonl_heading_candidates(
        paragraphs,
        native_candidates,
        jsonl_candidates,
    )

    assert [item["title"] for item in merged] == ["一、基本情况", "风险管理"]
    assert all(item["source_type"] == "docx_jsonl_heading" for item in merged)
    assert all("jsonl_level" not in item for item in merged)
    assert [item["sort_index"] for item in merged] == [0, 2]
    assert stats == {"matched": 2, "added": 1, "merged": 1, "unmatched": 0, "ambiguous": 0}


def test_docx_pipeline_drops_unmatched_and_ambiguous_jsonl_headings(tmp_path):
    load_operator_main(OPERATOR_DIR)
    docx_pipeline = sys.modules["docx_pipeline"]
    docx_path = tmp_path / "report.docx"
    doc = Document()
    doc.add_paragraph("重复标题")
    doc.add_paragraph("正文一。")
    doc.add_paragraph("重复标题")
    doc.add_paragraph("正文二。")
    doc.save(docx_path)

    paragraphs = docx_pipeline.extract_docx_paragraphs(str(docx_path))
    merged, stats = docx_pipeline.merge_jsonl_heading_candidates(
        paragraphs,
        [],
        [
            {"title": "重复标题", "source_type": "jsonl_heading"},
            {"title": "不存在标题", "source_type": "jsonl_heading"},
        ],
    )

    assert merged == []
    assert stats == {"matched": 0, "added": 0, "merged": 0, "unmatched": 1, "ambiguous": 1}


def test_docx_annotate_extracts_native_paragraphs_once(monkeypatch, tmp_path):
    load_operator_main(OPERATOR_DIR)
    gen_annotator = sys.modules["gen_annotator"]
    docx_pipeline = sys.modules["docx_pipeline"]
    docx_path = tmp_path / "report.docx"
    doc = Document()
    doc.add_paragraph("报告标题", style="Title")
    doc.add_paragraph("普通正文。")
    doc.save(docx_path)

    annotator = _dummy_annotator(gen_annotator, tmp_path)
    annotator.original_file_path = str(docx_path)
    annotator.working_docx_path = str(docx_path)
    annotator.document_title = ""
    calls = 0
    original_extract = docx_pipeline.extract_docx_paragraphs

    def counted_extract(path):
        nonlocal calls
        calls += 1
        return original_extract(path)

    monkeypatch.setattr(docx_pipeline, "extract_docx_paragraphs", counted_extract)
    monkeypatch.setattr(annotator, "fallback_strategy", lambda: True)

    assert annotator.annotate() is True
    assert calls == 1


def test_docx_fallback_without_candidates_outputs_native_paragraphs(monkeypatch, tmp_path):
    load_operator_main(OPERATOR_DIR)
    gen_annotator = sys.modules["gen_annotator"]
    docx_path = tmp_path / "plain.docx"
    doc = Document()
    doc.add_paragraph("普通正文第一段。")
    doc.add_paragraph("普通正文第二段。")
    doc.save(docx_path)

    annotator = _dummy_annotator(gen_annotator, tmp_path)
    annotator.original_file_path = str(docx_path)
    annotator.working_docx_path = str(docx_path)
    annotator.parsed_payload = None
    annotator.candidates_path = str(tmp_path / "plain_title_candidates.json")
    annotator.useful_response_path = str(tmp_path / "plain_useful_response.json")
    captured = {}

    monkeypatch.setattr(annotator, "finalize_output", lambda: captured.update(result=annotator.annotate_result) or True)

    assert annotator.fallback_strategy() is True
    assert captured["result"] == [
        {"content": "普通正文第一段。", "level": "para"},
        {"content": "普通正文第二段。", "level": "para"},
    ]
    assert annotator.quality_manual_check_reason == "未识别到可信章节标题"


def test_doc_extension_is_not_supported():
    load_operator_main(OPERATOR_DIR)
    gen_annotator = sys.modules["gen_annotator"]

    assert ".doc" not in gen_annotator.SUPPORTED_EXTENSIONS


def test_docx_jsonl_heading_is_prioritized_but_not_treated_as_layout_heading():
    load_operator_main(OPERATOR_DIR)
    title_pipeline = sys.modules["title_pipeline"]
    candidate = {
        "title": "风险管理",
        "rule_level": 0,
        "source_type": "docx_jsonl_heading",
        "jsonl_type": "heading",
        "font_size_max": 18,
        "sort_index": 3,
    }

    selected = title_pipeline.prepare_llm_candidates([candidate])

    assert selected == [candidate | {"layout_level_hint": 0, "section_scope_hint": ""}]
    assert title_pipeline.is_layout_heading_candidate(selected[0]) is False


def test_quality_eval_can_force_manual_check_without_overriding_hard_failure(monkeypatch, tmp_path):
    load_operator_main(OPERATOR_DIR)
    quality_module = sys.modules["reconstruct_quality_eval"]
    report_path = tmp_path / "report_chunk_eval.json"
    base_report = {
        "pass": True,
        "manual_check": False,
        "decision_level": "direct_pass",
        "grade": "A",
        "decision_reason": "通过。",
        "hard_fail_reasons": [],
        "manual_check_reasons": [],
        "paths": {"report": str(report_path)},
    }

    monkeypatch.setattr(
        quality_module,
        "evaluate_reconstruct_quality",
        lambda **kwargs: dict(base_report),
    )

    summary = quality_module.run_quality_eval_for_reconstruct(
        annotate_result_path=tmp_path / "annotate.json",
        raw_file_path=tmp_path / "raw.docx",
        output_dir=tmp_path,
        manual_check_reason="未识别到可信章节标题",
    )

    assert summary["pass"] is False
    assert summary["manual_check"] is True
    assert summary["decision_level"] == "manual_check"
    assert "未识别到可信章节标题" in summary["decision_reason"]
    saved_report = json.loads(report_path.read_text(encoding="utf-8"))
    assert saved_report["manual_check_reasons"] == ["未识别到可信章节标题"]

    hard_fail_report = {
        **base_report,
        "pass": False,
        "decision_level": "fail",
        "grade": "F",
        "hard_fail_reasons": ["未生成任何切片"],
    }
    monkeypatch.setattr(
        quality_module,
        "evaluate_reconstruct_quality",
        lambda **kwargs: hard_fail_report,
    )
    hard_fail_summary = quality_module.run_quality_eval_for_reconstruct(
        annotate_result_path=tmp_path / "annotate.json",
        raw_file_path=tmp_path / "raw.docx",
        output_dir=tmp_path,
        manual_check_reason="未识别到可信章节标题",
    )

    assert hard_fail_summary["decision_level"] == "fail"
    assert hard_fail_summary["manual_check"] is False


def test_pdf_text_strategy_accepts_weak_title_candidates(monkeypatch, tmp_path):
    load_operator_main(OPERATOR_DIR)
    gen_annotator = sys.modules["gen_annotator"]
    annotator = _dummy_annotator(gen_annotator, tmp_path)
    annotator.parsed_file_str = _usable_pdf_text()
    received: list[list[dict[str, Any]]] = []

    monkeypatch.setattr(annotator, "detect_file_type", lambda path: "pdf")
    monkeypatch.setattr(annotator, "is_complex_pdf_layout", lambda path: False)
    monkeypatch.setattr(annotator, "extract_title_candidates_from_text", lambda structured_lines=None: [{"title": "一、概述"}])
    monkeypatch.setattr(annotator, "parse_pages_with_vl", lambda path: (_ for _ in ()).throw(AssertionError("VL should not run")))
    monkeypatch.setattr(annotator, "run_text_or_candidate_strategy", lambda candidates, structured_lines=None: received.append(candidates) or True)

    assert annotator.fallback_strategy() is True
    assert received == [[{"title": "一、概述"}]]


def test_pdf_fallback_uses_layout_for_complex_pdf_before_plain_text(monkeypatch, tmp_path):
    load_operator_main(OPERATOR_DIR)
    gen_annotator = sys.modules["gen_annotator"]
    annotator = _dummy_annotator(gen_annotator, tmp_path)
    calls: list[str] = []

    monkeypatch.setattr(annotator, "detect_file_type", lambda path: "pdf")
    monkeypatch.setattr(annotator, "is_complex_pdf_layout", lambda path: True)
    monkeypatch.setattr(annotator, "run_pdf_layout_strategy", lambda path: calls.append("layout") or True)
    monkeypatch.setattr(annotator, "extract_pdf_text", lambda path: (_ for _ in ()).throw(AssertionError("plain PyMuPDF text should not run")))
    monkeypatch.setattr(annotator, "parse_pages_with_vl", lambda path: (_ for _ in ()).throw(AssertionError("VL should not run")))

    assert annotator.fallback_strategy() is True
    assert calls == ["layout"]


def test_pdf_fallback_prefers_jsonl_layout_for_complex_pdf(monkeypatch, tmp_path):
    load_operator_main(OPERATOR_DIR)
    gen_annotator = sys.modules["gen_annotator"]
    annotator = _dummy_annotator(gen_annotator, tmp_path)
    calls: list[str] = []

    monkeypatch.setattr(annotator, "detect_file_type", lambda path: "pdf")
    monkeypatch.setattr(annotator, "is_complex_pdf_layout", lambda path: True)
    monkeypatch.setattr(annotator, "has_jsonl_payload", lambda: True)
    monkeypatch.setattr(annotator, "run_jsonl_layout_strategy", lambda reason: calls.append(f"jsonl:{reason}") or True)
    monkeypatch.setattr(annotator, "run_pdf_layout_strategy", lambda path: (_ for _ in ()).throw(AssertionError("layout should not run")))
    monkeypatch.setattr(annotator, "parse_pages_with_vl", lambda path: (_ for _ in ()).throw(AssertionError("VL should not run")))

    assert annotator.fallback_strategy() is True
    assert calls == ["jsonl:complex_pdf_jsonl"]


def test_pdf_jsonl_layout_failure_falls_back_to_layout(monkeypatch, tmp_path):
    load_operator_main(OPERATOR_DIR)
    gen_annotator = sys.modules["gen_annotator"]
    annotator = _dummy_annotator(gen_annotator, tmp_path)
    calls: list[str] = []

    monkeypatch.setattr(annotator, "detect_file_type", lambda path: "pdf")
    monkeypatch.setattr(annotator, "is_complex_pdf_layout", lambda path: True)
    monkeypatch.setattr(annotator, "has_jsonl_payload", lambda: True)
    monkeypatch.setattr(annotator, "run_jsonl_layout_strategy", lambda reason: calls.append(f"jsonl:{reason}") or False)
    monkeypatch.setattr(annotator, "run_pdf_layout_strategy", lambda path: calls.append("layout") or True)
    monkeypatch.setattr(annotator, "parse_pages_with_vl", lambda path: (_ for _ in ()).throw(AssertionError("VL should not run")))

    assert annotator.fallback_strategy() is True
    assert calls == ["jsonl:complex_pdf_jsonl", "layout"]


def test_json_and_jsonl_payloads_parse_to_same_element_list(tmp_path):
    load_operator_main(OPERATOR_DIR)
    gen_annotator = sys.modules["gen_annotator"]
    items = [
        {"type": "heading", "attrs": {"level": 1}, "content": [{"type": "text", "text": "标题"}]},
        {"type": "paragraph", "attrs": {}, "content": [{"type": "text", "text": "正文"}]},
    ]

    parsed_json = gen_annotator.FileAssetAnnotator.parse_payload(json.dumps(items, ensure_ascii=False))
    parsed_jsonl = gen_annotator.FileAssetAnnotator.parse_payload(
        "\n".join(json.dumps(item, ensure_ascii=False) for item in items)
    )

    assert parsed_json == items
    assert parsed_jsonl == items


def test_jsonl_layout_saves_platform_ocr_block_diagnostics(monkeypatch, tmp_path):
    load_operator_main(OPERATOR_DIR)
    gen_annotator = sys.modules["gen_annotator"]
    annotator = _dummy_annotator(gen_annotator, tmp_path)
    annotator.parsed_payload = [
        {"type": "heading", "attrs": {"metadata": {"coordinates": {"points": [[0, 0], [10, 10]]}}}, "content": []}
    ]
    annotator.ocr_jsonl_layout_blocks_path = str(tmp_path / "test_file_ocr_jsonl_layout_blocks.json")
    saved = {}

    monkeypatch.setattr(gen_annotator, "jsonl_items_have_coordinates", lambda items: True)
    monkeypatch.setattr(
        gen_annotator,
        "extract_jsonl_layout_text",
        lambda items, return_blocks, return_structured: (
            "标题\n正文",
            {"output_text_length": 4, "block_count": 2},
            [{"text": "标题"}, {"text": "正文"}],
            [{"text": "标题", "kind": "semantic_heading"}, {"text": "正文", "kind": "body"}],
        ),
    )
    annotator.save_json = lambda path, data: saved.update(path=path, data=data)
    annotator.run_pdf_text_strategy = lambda text, source, structured_lines=None: True

    assert annotator.run_jsonl_layout_strategy("test") is True
    assert saved["path"] == annotator.ocr_jsonl_layout_blocks_path
    assert saved["path"].endswith("_ocr_jsonl_layout_blocks.json")


def test_independent_ocr_layout_strategy_is_removed(tmp_path):
    load_operator_main(OPERATOR_DIR)
    gen_annotator = sys.modules["gen_annotator"]

    assert not hasattr(gen_annotator.FileAssetAnnotator, "has_ocr_layout_payload")
    assert not hasattr(gen_annotator.FileAssetAnnotator, "run_ocr_layout_strategy")


def test_pdf_layout_failure_falls_back_to_pymupdf_text(monkeypatch, tmp_path):
    load_operator_main(OPERATOR_DIR)
    gen_annotator = sys.modules["gen_annotator"]
    annotator = _dummy_annotator(gen_annotator, tmp_path)
    received_texts: list[str] = []

    monkeypatch.setattr(annotator, "detect_file_type", lambda path: "pdf")
    monkeypatch.setattr(annotator, "is_complex_pdf_layout", lambda path: True)
    monkeypatch.setattr(annotator, "run_pdf_layout_strategy", lambda path: False)
    monkeypatch.setattr(annotator, "extract_pdf_text", lambda path: _usable_pdf_text())
    monkeypatch.setattr(annotator, "extract_title_candidates_from_text", lambda structured_lines=None: [{"title": "Title A"}, {"title": "Title B"}])
    monkeypatch.setattr(annotator, "parse_pages_with_vl", lambda path: (_ for _ in ()).throw(AssertionError("VL should not run")))
    monkeypatch.setattr(annotator, "run_text_or_candidate_strategy", lambda candidates, structured_lines=None: received_texts.append(annotator.parsed_file_str) or True)

    assert annotator.fallback_strategy() is True
    assert received_texts and received_texts[0] == _usable_pdf_text()


def test_pdf_layout_strategy_saves_block_details(monkeypatch, tmp_path):
    load_operator_main(OPERATOR_DIR)
    gen_annotator = sys.modules["gen_annotator"]
    annotator = _dummy_annotator(gen_annotator, tmp_path)
    layout_blocks = [{
        "page_number": 1,
        "logical_page": 0,
        "zone_id": 0,
        "local_column_id": 0,
        "x0": 1,
        "y0": 2,
        "x1": 3,
        "y1": 4,
        "text": "layout text",
        "filter_reason": "",
        "sort_index": 0,
    }]

    monkeypatch.setattr(
        gen_annotator,
        "extract_pdf_layout_text",
        lambda path, return_blocks=False, return_structured=False: (
            "layout text",
            {"output_text_length": 11, "wide_page_count": 1, "zone_count": 1, "catalog_page_numbers": [3]},
            layout_blocks,
            [{"text": "layout text", "kind": "body"}],
        ),
    )
    received_structured_lines: list[list[dict[str, str]]] = []
    monkeypatch.setattr(
        annotator,
        "run_pdf_text_strategy",
        lambda text, source, structured_lines=None: received_structured_lines.append(structured_lines or []) or True,
    )

    assert annotator.run_pdf_layout_strategy("mock.pdf") is True
    assert Path(annotator.pdf_layout_blocks_path).exists()
    assert json.loads(Path(annotator.pdf_layout_blocks_path).read_text(encoding="utf-8")) == layout_blocks
    assert received_structured_lines == [[{"text": "layout text", "kind": "body"}]]


def test_pdf_layout_sort_reads_wide_page_left_then_right(tmp_path):
    load_operator_main(OPERATOR_DIR)
    pdf_layout = sys.modules["pdf_layout"]
    blocks = [
        {"page_number": 1, "block_index": 2, "page_width": 1200, "page_height": 800, "x0": 700, "y0": 10, "x1": 900, "y1": 50, "text": "right-top"},
        {"page_number": 1, "block_index": 1, "page_width": 1200, "page_height": 800, "x0": 100, "y0": 100, "x1": 300, "y1": 140, "text": "left-bottom"},
        {"page_number": 1, "block_index": 0, "page_width": 1200, "page_height": 800, "x0": 100, "y0": 10, "x1": 300, "y1": 50, "text": "left-top"},
    ]

    sorted_texts = [item["text"] for item in pdf_layout.sort_pdf_layout_blocks(blocks)]

    assert sorted_texts == ["left-top", "left-bottom", "right-top"]


def test_pdf_layout_zone_order_before_column_order(tmp_path):
    load_operator_main(OPERATOR_DIR)
    pdf_layout = sys.modules["pdf_layout"]
    blocks = []
    for zone_start, prefix in [(10, "top"), (200, "bottom")]:
        for offset in [0, 12, 24]:
            blocks.append({
                "page_number": 1,
                "block_index": len(blocks),
                "page_width": 600,
                "page_height": 800,
                "x0": 80,
                "y0": zone_start + offset,
                "x1": 220,
                "y1": zone_start + offset + 8,
                "block_height": 8,
                "text": f"{prefix}-left-{offset}",
            })
            blocks.append({
                "page_number": 1,
                "block_index": len(blocks),
                "page_width": 600,
                "page_height": 800,
                "x0": 360,
                "y0": zone_start + offset,
                "x1": 520,
                "y1": zone_start + offset + 8,
                "block_height": 8,
                "text": f"{prefix}-right-{offset}",
            })

    sorted_texts = [item["text"] for item in pdf_layout.sort_pdf_layout_blocks(blocks)]

    assert sorted_texts.index("top-right-24") < sorted_texts.index("bottom-left-0")
    assert sorted_texts.index("top-left-24") < sorted_texts.index("top-right-0")


def test_pdf_layout_cross_column_title_before_two_column_body(tmp_path):
    load_operator_main(OPERATOR_DIR)
    pdf_layout = sys.modules["pdf_layout"]
    blocks = [{
        "page_number": 1,
        "block_index": 0,
        "page_width": 600,
        "page_height": 800,
        "x0": 50,
        "y0": 10,
        "x1": 560,
        "y1": 20,
        "block_height": 10,
        "text": "cross-title",
    }]
    for offset in [24, 36, 48]:
        blocks.append({
            "page_number": 1,
            "block_index": len(blocks),
            "page_width": 600,
            "page_height": 800,
            "x0": 80,
            "y0": offset,
            "x1": 220,
            "y1": offset + 8,
            "block_height": 8,
            "text": f"left-{offset}",
        })
        blocks.append({
            "page_number": 1,
            "block_index": len(blocks),
            "page_width": 600,
            "page_height": 800,
            "x0": 360,
            "y0": offset,
            "x1": 520,
            "y1": offset + 8,
            "block_height": 8,
            "text": f"right-{offset}",
        })

    sorted_texts = [item["text"] for item in pdf_layout.sort_pdf_layout_blocks(blocks)]

    assert sorted_texts[0] == "cross-title"
    assert sorted_texts.index("left-48") < sorted_texts.index("right-24")


def test_pdf_layout_block_details_include_filter_reason(tmp_path):
    load_operator_main(OPERATOR_DIR)
    pdf_layout = sys.modules["pdf_layout"]
    blocks = []
    for page in [1, 2, 3]:
        blocks.append({
            "page_number": page,
            "block_index": len(blocks),
            "page_width": 600,
            "page_height": 800,
            "x0": 20,
            "y0": 10,
            "x1": 120,
            "y1": 20,
            "block_height": 10,
            "text": "HEADER",
            "normalized": "HEADER",
        })
        blocks.append({
            "page_number": page,
            "block_index": len(blocks),
            "page_width": 600,
            "page_height": 800,
            "x0": 300,
            "y0": 770,
            "x1": 320,
            "y1": 780,
            "block_height": 10,
            "text": str(page),
            "normalized": str(page),
        })
    blocks.append({
        "page_number": 4,
        "block_index": len(blocks),
        "page_width": 600,
        "page_height": 800,
        "x0": 20,
        "y0": 100,
        "x1": 30,
        "y1": 180,
        "block_height": 80,
        "text": "A\nB\nC\nD",
        "normalized": "ABCD",
    })

    keyed_blocks = pdf_layout.enrich_sort_keys(blocks)
    kept, _, filtered = pdf_layout.filter_pdf_layout_noise(keyed_blocks, include_details=True)
    details = pdf_layout.build_layout_block_details(pdf_layout.sort_pdf_layout_blocks(kept), filtered)
    reasons = {item["filter_reason"] for item in details}

    assert "repeated_header_footer" in reasons
    assert "page_number" in reasons
    assert "vertical_decoration" in reasons
    assert all("raw_text" in item for item in details)


def test_pdf_layout_repairs_internal_line_breaks(tmp_path):
    load_operator_main(OPERATOR_DIR)
    pdf_layout = sys.modules["pdf_layout"]

    assert pdf_layout.repair_internal_line_breaks("这是第一行\n这是第二行") == ("这是第一行这是第二行", 1)
    assert pdf_layout.repair_internal_line_breaks("本行以句号结束。\n下一句开始") == ("本行以句号结束。\n下一句开始", 0)
    assert pdf_layout.repair_internal_line_breaks("一、标题\n正文内容") == ("一、标题\n正文内容", 0)
    assert pdf_layout.repair_internal_line_breaks("图 1：说明\n资料来源：公司公告") == ("图 1：说明\n资料来源：公司公告", 0)
    assert pdf_layout.repair_internal_line_breaks("资产总额\n69,590.21 亿元") == ("资产总额\n69,590.21 亿元", 0)


def test_pdf_layout_repairs_adjacent_blocks_in_same_flow(tmp_path):
    load_operator_main(OPERATOR_DIR)
    pdf_layout = sys.modules["pdf_layout"]
    blocks = [
        {
            "page_number": 1,
            "logical_page": 0,
            "zone_id": 0,
            "local_column_id": 0,
            "block_index": 0,
            "x0": 100,
            "y0": 100,
            "x1": 300,
            "y1": 112,
            "block_width": 200,
            "block_height": 12,
            "text": "本行披露范围包括",
            "sort_index": 0,
        },
        {
            "page_number": 1,
            "logical_page": 0,
            "zone_id": 0,
            "local_column_id": 0,
            "block_index": 1,
            "x0": 102,
            "y0": 116,
            "x1": 302,
            "y1": 128,
            "block_width": 200,
            "block_height": 12,
            "text": "总部及辖内机构",
            "sort_index": 1,
        },
    ]

    repaired, stats = pdf_layout.repair_layout_paragraphs(blocks)

    assert len(repaired) == 1
    assert repaired[0]["text"] == "本行披露范围包括总部及辖内机构"
    assert repaired[0]["raw_text"] == "本行披露范围包括\n总部及辖内机构"
    assert stats["merged_adjacent_block_count"] == 1


def test_pdf_layout_does_not_merge_adjacent_blocks_across_zone_or_column(tmp_path):
    load_operator_main(OPERATOR_DIR)
    pdf_layout = sys.modules["pdf_layout"]
    first = {
        "page_number": 1,
        "logical_page": 0,
        "zone_id": 0,
        "local_column_id": 0,
        "block_index": 0,
        "x0": 100,
        "y0": 100,
        "x1": 300,
        "y1": 112,
        "block_width": 200,
        "block_height": 12,
        "text": "本行披露范围包括",
        "sort_index": 0,
    }
    across_zone = dict(first, zone_id=1, block_index=1, y0=116, y1=128, text="总部及辖内机构", sort_index=1)
    across_column = dict(first, local_column_id=1, block_index=2, y0=116, y1=128, text="总部及辖内机构", sort_index=1)

    repaired_zone, zone_stats = pdf_layout.repair_layout_paragraphs([first, across_zone])
    repaired_column, column_stats = pdf_layout.repair_layout_paragraphs([first, across_column])

    assert len(repaired_zone) == 2
    assert len(repaired_column) == 2
    assert zone_stats["merged_adjacent_block_count"] == 0
    assert column_stats["merged_adjacent_block_count"] == 0


def test_pdf_layout_reorders_parallel_heading_sections(tmp_path):
    load_operator_main(OPERATOR_DIR)
    pdf_layout = sys.modules["pdf_layout"]
    blocks = [
        {
            "page_number": 1,
            "logical_page": 0,
            "zone_id": 1,
            "local_column_id": 0,
            "block_index": 0,
            "page_width": 600,
            "x0": 60,
            "y0": 100,
            "x1": 120,
            "y1": 116,
            "text": "编制范围",
            "sort_index": 0,
        },
        {
            "page_number": 1,
            "logical_page": 0,
            "zone_id": 1,
            "local_column_id": 0,
            "block_index": 1,
            "page_width": 600,
            "x0": 320,
            "y0": 100,
            "x1": 380,
            "y1": 116,
            "text": "汇报原则",
            "sort_index": 1,
        },
        {
            "page_number": 1,
            "logical_page": 0,
            "zone_id": 2,
            "local_column_id": 0,
            "block_index": 2,
            "page_width": 600,
            "x0": 60,
            "y0": 130,
            "x1": 260,
            "y1": 150,
            "text": "组织范围正文",
            "sort_index": 2,
        },
        {
            "page_number": 1,
            "logical_page": 0,
            "zone_id": 2,
            "local_column_id": 1,
            "block_index": 3,
            "page_width": 600,
            "x0": 320,
            "y0": 130,
            "x1": 520,
            "y1": 150,
            "text": "重要性正文",
            "sort_index": 3,
        },
    ]

    reordered, stats = pdf_layout.reorder_parallel_heading_sections(blocks)

    assert [item["text"] for item in reordered] == ["编制范围", "组织范围正文", "汇报原则", "重要性正文"]
    assert stats["parallel_heading_section_count"] == 1


def test_pdf_layout_detects_catalog_page(tmp_path):
    load_operator_main(OPERATOR_DIR)
    pdf_layout = sys.modules["pdf_layout"]
    blocks = [
        {"page_number": 3, "logical_page": 0, "text": "\u76ee\u5f55", "x0": 80, "y0": 40},
        {"page_number": 3, "logical_page": 0, "text": "\u4e00\u3001ESG\u7ba1\u7406 ...... 10", "x0": 80, "y0": 80},
        {"page_number": 3, "logical_page": 0, "text": "\u4e8c\u3001\u98ce\u9669\u7ba1\u7406 23", "x0": 80, "y0": 100},
        {"page_number": 3, "logical_page": 0, "text": "\u4e09\u3001\u7eff\u8272\u91d1\u878d 36", "x0": 80, "y0": 120},
        {"page_number": 11, "logical_page": 0, "text": "\u4e00\u3001\u771f\u5b9e\u6b63\u6587", "x0": 80, "y0": 80},
    ]

    marked, stats = pdf_layout.mark_catalog_blocks(blocks)

    assert stats["catalog_page_numbers"] == [3]
    assert stats["catalog_page_count"] == 1
    assert stats["catalog_block_count"] == 4
    assert [item["kind"] for item in marked[:4]] == ["catalog", "catalog", "catalog", "catalog"]
    assert marked[-1]["kind"] == "body"


def test_pdf_layout_does_not_mark_normal_body_page_as_catalog(tmp_path):
    load_operator_main(OPERATOR_DIR)
    pdf_layout = sys.modules["pdf_layout"]
    blocks = [
        {"page_number": 1, "logical_page": 0, "text": "\u4e00\u3001\u771f\u5b9e\u6b63\u6587", "x0": 80, "y0": 80},
        {"page_number": 1, "logical_page": 0, "text": "\u8fd9\u91cc\u662f\u6b63\u6587\u5185\u5bb9\u3002", "x0": 80, "y0": 100},
        {"page_number": 1, "logical_page": 0, "text": "\u7b2c2\u9875\u4e5f\u53ea\u662f\u6b63\u6587\u6570\u5b57", "x0": 80, "y0": 120},
    ]

    marked, stats = pdf_layout.mark_catalog_blocks(blocks)

    assert stats["catalog_page_numbers"] == []
    assert all(item["kind"] == "body" for item in marked)


def test_pdf_layout_catalog_marking_preserves_non_catalog_kinds(tmp_path):
    load_operator_main(OPERATOR_DIR)
    pdf_layout = sys.modules["pdf_layout"]
    blocks = [
        {
            "page_number": 1,
            "logical_page": 0,
            "text": "\u7ed3\u8bba",
            "kind": "semantic_heading",
            "x0": 80,
            "y0": 80,
        },
        {
            "page_number": 1,
            "logical_page": 0,
            "text": "\u8868\u683c\u5185\u5bb9",
            "kind": "table_text",
            "x0": 80,
            "y0": 120,
        },
        {
            "page_number": 1,
            "logical_page": 0,
            "text": "\u8d44\u6599\u6765\u6e90",
            "kind": "figure_caption",
            "x0": 80,
            "y0": 160,
        },
    ]

    marked, stats = pdf_layout.mark_catalog_blocks(blocks)

    assert stats["catalog_page_numbers"] == []
    assert [item["kind"] for item in marked] == [
        "semantic_heading",
        "table_text",
        "figure_caption",
    ]


def test_jsonl_layout_maps_platform_table_and_caption_kinds(tmp_path):
    load_operator_main(OPERATOR_DIR)
    jsonl_layout = sys.modules["jsonl_layout"]

    assert jsonl_layout._jsonl_kind("capturedTable") == "table_text"
    assert jsonl_layout._jsonl_kind("caption") == "figure_caption"


def test_pdf_layout_title_candidates_skip_catalog_lines(tmp_path):
    load_operator_main(OPERATOR_DIR)
    gen_annotator = sys.modules["gen_annotator"]
    annotator = _dummy_annotator(gen_annotator, tmp_path)
    annotator.candidates_path = str(tmp_path / "candidates.json")
    annotator.parsed_file_str = "\n".join([
        "\u76ee\u5f55",
        "\u4e00\u3001ESG\u7ba1\u7406 ...... 10",
        "\u4e00\u3001\u771f\u5b9e\u7ae0\u8282",
    ])
    structured_lines = [
        {"text": "\u76ee\u5f55", "kind": "catalog"},
        {"text": "\u4e00\u3001ESG\u7ba1\u7406 ...... 10", "kind": "catalog"},
        {"text": "\u4e00\u3001\u771f\u5b9e\u7ae0\u8282", "kind": "body"},
    ]

    candidates = annotator.extract_title_candidates_from_text(structured_lines=structured_lines)
    titles = [item["title"] for item in candidates]

    assert "\u4e00\u3001ESG\u7ba1\u7406 ...... 10" not in titles
    assert "\u4e00\u3001\u771f\u5b9e\u7ae0\u8282" in titles


def test_pdf_layout_scores_visual_heading_by_font_size(tmp_path):
    load_operator_main(OPERATOR_DIR)
    pdf_layout = sys.modules["pdf_layout"]
    blocks = [
        {
            "page_number": 1,
            "logical_page": 0,
            "text": "\u6b63\u6587\u5185\u5bb9\u8db3\u591f\u957f\u7528\u4e8e\u4f30\u7b97\u57fa\u51c6\u5b57\u53f7",
            "font_size_avg": 9.0,
            "font_size_max": 9.0,
            "y0": 140,
            "page_height": 800,
        },
        {
            "page_number": 1,
            "logical_page": 0,
            "text": "\u7f16\u5236\u8303\u56f4",
            "font_size_avg": 14.0,
            "font_size_max": 14.0,
            "bold_signal": True,
            "y0": 90,
            "page_height": 800,
        },
    ]

    scored, stats = pdf_layout.add_visual_heading_scores(blocks)

    assert stats["visual_heading_candidate_count"] == 1
    assert scored[1]["visual_heading_score"] >= pdf_layout.VISUAL_HEADING_SCORE_THRESHOLD
    assert scored[1]["body_font_size"] == 9.0


def test_pdf_layout_does_not_score_metric_as_visual_heading(tmp_path):
    load_operator_main(OPERATOR_DIR)
    pdf_layout = sys.modules["pdf_layout"]
    block = {
        "page_number": 1,
        "logical_page": 0,
        "text": "69,590.21 \u4ebf\u5143",
        "font_size_avg": 18.0,
        "font_size_max": 18.0,
        "bold_signal": True,
        "y0": 80,
        "page_height": 800,
    }

    assert pdf_layout.score_visual_heading(block, 9.0) == 0.0


def test_pdf_layout_visual_lines_enter_title_candidates(tmp_path):
    load_operator_main(OPERATOR_DIR)
    gen_annotator = sys.modules["gen_annotator"]
    annotator = _dummy_annotator(gen_annotator, tmp_path)
    annotator.candidates_path = str(tmp_path / "visual_candidates.json")
    annotator.parsed_file_str = "\n".join([
        "\u76ee\u5f55",
        "\u7f16\u5236\u8303\u56f4",
        "\u8fd9\u91cc\u662f\u6b63\u6587\u5185\u5bb9\u3002",
    ])
    structured_lines = [
        {"text": "\u76ee\u5f55", "kind": "catalog", "visual_heading_score": 5.0, "font_size_max": 20.0, "bold_signal": True},
        {"text": "\u7f16\u5236\u8303\u56f4", "kind": "body", "visual_heading_score": 4.0, "font_size_max": 14.0, "bold_signal": True},
        {"text": "\u8fd9\u91cc\u662f\u6b63\u6587\u5185\u5bb9\u3002", "kind": "body", "visual_heading_score": 0.0, "font_size_max": 9.0, "bold_signal": False},
    ]

    candidates = annotator.extract_title_candidates_from_text(structured_lines=structured_lines)

    assert [item["title"] for item in candidates] == ["\u7f16\u5236\u8303\u56f4"]
    assert candidates[0]["source_type"] == "pdf_layout_visual"
    assert candidates[0]["rule_level"] == 0


def test_pdf_layout_cover_title_is_skipped_by_title_candidates(tmp_path):
    load_operator_main(OPERATOR_DIR)
    gen_annotator = sys.modules["gen_annotator"]
    annotator = _dummy_annotator(gen_annotator, tmp_path)
    annotator.candidates_path = str(tmp_path / "cover_candidates.json")
    annotator.parsed_file_str = "\n".join([
        "\u793e\u4f1a\u8d23\u4efb(\u73af\u5883\u3001\u793e\u4f1a\u53ca\u6cbb\u7406)\u62a5\u544a",
        "\u62a5\u544a\u8bf4\u660e",
    ])
    structured_lines = [
        {
            "text": "\u793e\u4f1a\u8d23\u4efb(\u73af\u5883\u3001\u793e\u4f1a\u53ca\u6cbb\u7406)\u62a5\u544a",
            "kind": "cover_title",
            "visual_heading_score": 5.5,
            "font_size_max": 26.0,
            "bold_signal": True,
        },
        {"text": "\u62a5\u544a\u8bf4\u660e", "kind": "body", "visual_heading_score": 5.5, "font_size_max": 22.0},
    ]

    candidates = annotator.extract_title_candidates_from_text(structured_lines=structured_lines)

    assert [item["title"] for item in candidates] == ["\u62a5\u544a\u8bf4\u660e"]


def test_pdf_layout_weak_visual_lines_enter_title_candidates(tmp_path):
    load_operator_main(OPERATOR_DIR)
    gen_annotator = sys.modules["gen_annotator"]
    annotator = _dummy_annotator(gen_annotator, tmp_path)
    annotator.candidates_path = str(tmp_path / "weak_visual_candidates.json")
    annotator.parsed_file_str = "\n".join([
        "\u8463\u4e8b\u4f1aESG \u7ba1\u6cbb\u53ca\u76d1\u7763",
        "\u672c\u884c\u8463\u4e8b\u4f1a\u6301\u7eed\u5b8c\u5584ESG\u7ba1\u6cbb\u4f53\u7cfb\u3002",
    ])
    structured_lines = [
        {"text": "\u8463\u4e8b\u4f1aESG \u7ba1\u6cbb\u53ca\u76d1\u7763", "kind": "weak_visual_heading", "visual_heading_score": 1.5, "font_size_max": 10.0},
        {"text": "\u672c\u884c\u8463\u4e8b\u4f1a\u6301\u7eed\u5b8c\u5584ESG\u7ba1\u6cbb\u4f53\u7cfb\u3002", "kind": "body", "visual_heading_score": 0.0, "font_size_max": 9.0},
    ]

    candidates = annotator.extract_title_candidates_from_text(structured_lines=structured_lines)

    assert [item["title"] for item in candidates] == ["\u8463\u4e8b\u4f1aESG \u7ba1\u6cbb\u53ca\u76d1\u7763"]
    assert candidates[0]["source_type"] == "pdf_layout_weak_visual"


def test_pdf_layout_splits_heading_body_inside_block(tmp_path):
    load_operator_main(OPERATOR_DIR)
    pdf_layout = sys.modules["pdf_layout"]
    block = {
        "page_number": 1,
        "logical_page": 0,
        "zone_id": 0,
        "local_column_id": 0,
        "block_index": 0,
        "x0": 80,
        "y0": 120,
        "x1": 420,
        "y1": 180,
        "block_width": 340,
        "block_height": 60,
        "text": "\u76ee\u6807\u4e0e\u6307\u6807\n\u672c\u884c\u5efa\u7acbESG\u76ee\u6807\u7ba1\u7406\u673a\u5236\uff0c\u5e76\u5c06\u91cd\u70b9\u6307\u6807\u7eb3\u5165\u8003\u6838\u3002",
        "raw_text": "\u76ee\u6807\u4e0e\u6307\u6807\n\u672c\u884c\u5efa\u7acbESG\u76ee\u6807\u7ba1\u7406\u673a\u5236\uff0c\u5e76\u5c06\u91cd\u70b9\u6307\u6807\u7eb3\u5165\u8003\u6838\u3002",
        "font_size_max": 10.0,
        "font_size_avg": 10.0,
        "body_font_size": 9.0,
        "visual_heading_score": 1.0,
    }

    repaired, stats = pdf_layout.repair_layout_paragraphs([block])

    assert [item["text"] for item in repaired] == [
        "\u76ee\u6807\u4e0e\u6307\u6807",
        "\u672c\u884c\u5efa\u7acbESG\u76ee\u6807\u7ba1\u7406\u673a\u5236\uff0c\u5e76\u5c06\u91cd\u70b9\u6307\u6807\u7eb3\u5165\u8003\u6838\u3002",
    ]
    assert repaired[0]["split_from_block"] is True
    assert repaired[0]["split_part"] == "heading"
    assert stats["split_heading_body_block_count"] == 1


def test_pdf_layout_does_not_split_plain_jsonl_paragraph_lead(tmp_path):
    load_operator_main(OPERATOR_DIR)
    pdf_layout = sys.modules["pdf_layout"]
    block = {
        "page_number": 3,
        "logical_page": 0,
        "zone_id": 0,
        "local_column_id": 0,
        "block_index": 0,
        "x0": 80,
        "y0": 120,
        "x1": 420,
        "y1": 180,
        "block_width": 340,
        "block_height": 60,
        "text": "\u5efa\u6750\u884c\u4e1a\u65b9\u9762,\u6211\u56fd\u5efa\u6750\u884c\u4e1a\u7164\u70ad\u9700\u6c42\n"
        "\u4ee5\u6c34\u6ce5\u7528\u7164\u4e3a\u4e3b\uff0c\u77ed\u671f\u9700\u6c42\u4ecd\u53d7\u623f\u5730\u4ea7\u5e02\u573a\u5f71\u54cd\u3002",
        "raw_text": "\u5efa\u6750\u884c\u4e1a\u65b9\u9762,\u6211\u56fd\u5efa\u6750\u884c\u4e1a\u7164\u70ad\u9700\u6c42\n"
        "\u4ee5\u6c34\u6ce5\u7528\u7164\u4e3a\u4e3b\uff0c\u77ed\u671f\u9700\u6c42\u4ecd\u53d7\u623f\u5730\u4ea7\u5e02\u573a\u5f71\u54cd\u3002",
        "jsonl_type": "paragraph",
        "font_size_max": 12.0,
        "font_size_avg": 12.0,
        "body_font_size": 12.0,
        "visual_heading_score": 0.0,
    }

    repaired, stats = pdf_layout.repair_layout_paragraphs([block])

    assert len(repaired) == 1
    assert repaired[0].get("split_from_block") is not True
    assert stats["split_heading_body_block_count"] == 0


def test_pdf_layout_still_splits_numbered_jsonl_heading_from_body(tmp_path):
    load_operator_main(OPERATOR_DIR)
    pdf_layout = sys.modules["pdf_layout"]
    block = {
        "page_number": 2,
        "logical_page": 0,
        "zone_id": 0,
        "local_column_id": 0,
        "block_index": 0,
        "x0": 80,
        "y0": 120,
        "x1": 420,
        "y1": 180,
        "block_width": 340,
        "block_height": 60,
        "text": "\u4e00\u3001\u5206\u6790\u601d\u8def\n"
        "\u7164\u70ad\u884c\u4e1a\u7684\u4fe1\u7528\u57fa\u672c\u9762\u5206\u6790\uff0c\u4e3b\u8981\u7ed3\u5408\u4f9b\u9700\u4e0e\u653f\u7b56\u53d8\u5316\u3002",
        "raw_text": "\u4e00\u3001\u5206\u6790\u601d\u8def\n"
        "\u7164\u70ad\u884c\u4e1a\u7684\u4fe1\u7528\u57fa\u672c\u9762\u5206\u6790\uff0c\u4e3b\u8981\u7ed3\u5408\u4f9b\u9700\u4e0e\u653f\u7b56\u53d8\u5316\u3002",
        "jsonl_type": "paragraph",
        "font_size_max": 12.0,
        "font_size_avg": 12.0,
        "body_font_size": 12.0,
        "visual_heading_score": 0.0,
    }

    repaired, stats = pdf_layout.repair_layout_paragraphs([block])

    assert [item["text"] for item in repaired] == [
        "\u4e00\u3001\u5206\u6790\u601d\u8def",
        "\u7164\u70ad\u884c\u4e1a\u7684\u4fe1\u7528\u57fa\u672c\u9762\u5206\u6790\uff0c\u4e3b\u8981\u7ed3\u5408\u4f9b\u9700\u4e0e\u653f\u7b56\u53d8\u5316\u3002",
    ]
    assert stats["split_heading_body_block_count"] == 1


def test_jsonl_layout_marks_first_page_report_heading_as_cover_title(tmp_path):
    load_operator_main(OPERATOR_DIR)
    jsonl_layout = sys.modules["jsonl_layout"]

    def item(text, y0, y1):
        return {
            "type": "heading",
            "attrs": {
                "level": 3,
                "metadata": {
                    "page_number": 1,
                    "coordinates": {
                        "layout_width": 595,
                        "layout_height": 842,
                        "points": [[100, y0], [100, y1], [480, y1], [480, y0]],
                    },
                },
            },
            "content": [{"type": "text", "text": text}],
        }

    _, diagnostics, blocks, structured_lines = jsonl_layout.extract_jsonl_layout_text(
        [
            item("\u4e2d\u56fd\u7164\u70ad\u884c\u4e1a\u5c55\u671b,2024\u5e741\u6708", 120, 150),
            item("\u6458\u8981", 360, 382),
        ],
        return_blocks=True,
        return_structured=True,
    )

    assert diagnostics["cover_titles"] == [
        "\u4e2d\u56fd\u7164\u70ad\u884c\u4e1a\u5c55\u671b,2024\u5e741\u6708"
    ]
    assert next(item for item in blocks if item["text"].startswith("\u4e2d\u56fd\u7164"))["kind"] == "cover_title"
    assert next(item for item in structured_lines if item["text"] == "\u6458\u8981")["kind"] != "cover_title"


def test_jsonl_layout_preserves_explicit_heading_through_layout_pipeline(tmp_path):
    load_operator_main(OPERATOR_DIR)
    jsonl_layout = sys.modules["jsonl_layout"]
    items = [{
        "type": "heading",
        "attrs": {
            "level": 3,
            "metadata": {
                "page_number": 12,
                "coordinates": {
                    "layout_width": 595,
                    "layout_height": 842,
                    "points": [[80, 420], [80, 445], [180, 445], [180, 420]],
                },
            },
        },
        "content": [{"type": "text", "text": "\u7ed3\u8bba"}],
    }]

    _, _, blocks, structured_lines = jsonl_layout.extract_jsonl_layout_text(
        items,
        return_blocks=True,
        return_structured=True,
    )

    assert blocks[0]["kind"] == "semantic_heading"
    assert structured_lines[0]["kind"] == "semantic_heading"


def test_layout_level_constraint_keeps_primary_chinese_numbering_at_level_one(tmp_path):
    load_operator_main(OPERATOR_DIR)
    title_pipeline = sys.modules["title_pipeline"]
    titles = [{"title": "\u4e00\u3001\u5206\u6790\u601d\u8def", "level": 2}]
    candidates = [{
        "title": "\u4e00\u3001\u5206\u6790\u601d\u8def",
        "source_type": "jsonl_heading",
        "jsonl_type": "heading",
        "rule_level": 1,
    }]

    constrained = title_pipeline.constrain_local_heading_levels(titles, candidates)

    assert constrained == [{"title": "\u4e00\u3001\u5206\u6790\u601d\u8def", "level": 1}]


def test_layout_level_constraint_applies_scope_consistency():
    load_operator_main(OPERATOR_DIR)
    title_pipeline = sys.modules["title_pipeline"]
    titles = [
        {"title": "治理篇", "level": 2},
        {"title": "监事会运作", "level": 1},
        {"title": "科技金融,赋能创新", "level": 1},
        {"title": "内部三级标题", "level": 3},
        {"title": "1. 明确下级编号", "level": 2},
    ]
    candidates = [
        {
            **_strong_layout_candidate("治理篇", 10, 100),
            "section_scope_hint": "main",
            "layout_level_hint": 1,
        },
        {
            **_strong_layout_candidate("监事会运作", 11, 110),
            "section_scope_hint": "local",
            "layout_level_hint": 1,
        },
        {
            **_strong_layout_candidate("科技金融,赋能创新", 12, 120),
            "section_scope_hint": "parallel_topic",
            "layout_level_hint": 1,
        },
        {
            **_strong_layout_candidate("内部三级标题", 13, 130),
            "section_scope_hint": "local",
            "layout_level_hint": 1,
        },
        {
            **_strong_layout_candidate("1. 明确下级编号", 14, 140),
            "section_scope_hint": "main",
            "layout_level_hint": 1,
            "rule_level": 2,
        },
    ]

    constrained = title_pipeline.constrain_local_heading_levels(titles, candidates)

    assert constrained == [
        {"title": "治理篇", "level": 1},
        {"title": "监事会运作", "level": 2},
        {"title": "科技金融,赋能创新", "level": 2},
        {"title": "内部三级标题", "level": 3},
        {"title": "1. 明确下级编号", "level": 2},
    ]


def test_layout_level_constraint_promotes_main_only_with_structure_evidence():
    load_operator_main(OPERATOR_DIR)
    title_pipeline = sys.modules["title_pipeline"]
    titles = [
        {"title": "领导致辞", "level": 1},
        {"title": "董事长致辞", "level": 2},
        {"title": "行长致辞", "level": 2},
        {"title": "关于我们", "level": 2},
        {"title": "公司简介", "level": 3},
        {"title": "ESG管理", "level": 2},
        {"title": "ESG治理", "level": 3},
        {"title": "治理篇", "level": 2},
    ]
    scopes = ["main", "main", "", "main", "", "main", "", "main"]
    candidates = []
    for index, (item, scope) in enumerate(zip(titles, scopes), 1):
        candidates.append({
            **_strong_layout_candidate(item["title"], index, index * 10),
            "section_scope_hint": scope,
            "layout_level_hint": 1,
        })

    constrained = title_pipeline.constrain_local_heading_levels(titles, candidates)
    levels = {item["title"]: item["level"] for item in constrained}

    assert levels["董事长致辞"] == 2
    assert levels["关于我们"] == 1
    assert levels["ESG管理"] == 1
    assert levels["治理篇"] == 1


def test_split_known_title_prefix_prefers_full_long_title(tmp_path):
    load_operator_main(OPERATOR_DIR)
    annotator_rules = sys.modules["annotator_rules"]
    known_titles = ["ESG \u7ba1\u7406", "ESG \u7ba1\u7406\u7b56\u7565\u53ca\u65b9\u9488"]

    assert annotator_rules.split_known_title_prefix("ESG \u7ba1\u7406\u7b56\u7565\u53ca\u65b9\u9488", known_titles) == (
        "ESG \u7ba1\u7406\u7b56\u7565\u53ca\u65b9\u9488",
        "",
    )
    assert annotator_rules.split_known_title_prefix("ESG \u7ba1\u7406\u7b56\u7565\u53ca\u65b9\u9488 \u672c\u884c\u9ad8\u5ea6\u91cd\u89c6", known_titles) == (
        "ESG \u7ba1\u7406\u7b56\u7565\u53ca\u65b9\u9488",
        "\u672c\u884c\u9ad8\u5ea6\u91cd\u89c6",
    )
    assert annotator_rules.split_known_title_prefix("ESG \u7ba1\u7406\u7b56\u7565\u53ca\u65b9\u9488", ["ESG \u7ba1\u7406"]) == (
        None,
        "ESG \u7ba1\u7406\u7b56\u7565\u53ca\u65b9\u9488",
    )


def test_remove_title_patterns_keeps_chinese_phrase_prefix(tmp_path):
    load_operator_main(OPERATOR_DIR)
    annotator_rules = sys.modules["annotator_rules"]

    patterns = annotator_rules.TITLE_PATTERNS
    assert annotator_rules.remove_title_patterns("\u79d1\u6280\u91d1\u878d,\u8d4b\u80fd\u521b\u65b0", patterns) == "\u79d1\u6280\u91d1\u878d,\u8d4b\u80fd\u521b\u65b0"
    assert annotator_rules.remove_title_patterns("\u7eff\u8272\u91d1\u878d,\u5b88\u62a4\u751f\u6001", patterns) == "\u7eff\u8272\u91d1\u878d,\u5b88\u62a4\u751f\u6001"
    assert annotator_rules.remove_title_patterns("\u4e00\u3001\u62a5\u544a\u8bf4\u660e", patterns) == "\u62a5\u544a\u8bf4\u660e"
    assert annotator_rules.remove_title_patterns("1. \u7f16\u5236\u8303\u56f4", patterns) == "\u7f16\u5236\u8303\u56f4"
    assert annotator_rules.remove_title_patterns("\uff08\u4e00\uff09\u6807\u9898", patterns) == "\u6807\u9898"


def test_semantic_title_words_recall_without_level_one(tmp_path):
    load_operator_main(OPERATOR_DIR)
    annotator_rules = sys.modules["annotator_rules"]

    assert annotator_rules.infer_title_level("\u7f16\u5236\u8303\u56f4") == 0
    assert annotator_rules.infer_title_level("\u98ce\u9669\u63ed\u793a") == 0
    assert annotator_rules.is_title_line("\u7f16\u5236\u8303\u56f4", "", "\u8fd9\u91cc\u662f\u6b63\u6587\u5185\u5bb9") is True
    assert annotator_rules.infer_title_level("\u4e00\u3001\u62a5\u544a\u8bf4\u660e") == 1
    assert annotator_rules.infer_title_level("1. \u7f16\u5236\u8303\u56f4") == 1


def test_numbered_body_sentence_is_not_a_title():
    load_operator_main(OPERATOR_DIR)
    annotator_rules = sys.modules["annotator_rules"]
    text = "（一）县委高度重视责任制落实。去年进一步完善了监督机制。"

    assert annotator_rules.is_likely_body_sentence(text) is True
    assert annotator_rules.is_title_line(text) is False
    assert annotator_rules.infer_title_level(text) == 0


def test_numbered_heading_without_sentence_punctuation_keeps_level():
    load_operator_main(OPERATOR_DIR)
    annotator_rules = sys.modules["annotator_rules"]
    text = "（一）合同履行与验收"

    assert annotator_rules.is_likely_body_sentence(text) is False
    assert annotator_rules.infer_title_level(text) == 2


def test_numbered_long_heading_without_sentence_punctuation_is_kept():
    load_operator_main(OPERATOR_DIR)
    annotator_rules = sys.modules["annotator_rules"]
    text = "（一）合同履行过程中各参与方权利义务以及验收标准和违约责任的具体约定"

    assert annotator_rules.is_likely_body_sentence(text) is False
    assert annotator_rules.is_title_line(text) is True
    assert annotator_rules.infer_title_level(text) == 2


def test_native_docx_does_not_keep_bold_numbered_body_as_title(tmp_path):
    load_operator_main(OPERATOR_DIR)
    gen_annotator = sys.modules["gen_annotator"]
    annotator = _dummy_annotator(gen_annotator, tmp_path)
    annotator.candidates_path = str(tmp_path / "title_candidates.json")
    source_path = tmp_path / "numbered-body.docx"
    document = Document()
    paragraph = document.add_paragraph()
    run = paragraph.add_run("（一）县委高度重视责任制落实。去年进一步完善了监督机制。")
    run.bold = True
    document.save(source_path)

    candidates = annotator.parse_native_docx_candidates(str(source_path))

    assert candidates == []


def test_build_llm_messages_includes_pdf_visual_fields(tmp_path):
    load_operator_main(OPERATOR_DIR)
    gen_annotator = sys.modules["gen_annotator"]
    annotator = _dummy_annotator(gen_annotator, tmp_path)

    messages = annotator.build_llm_messages([{
        "title": "\u62a5\u544a\u8bf4\u660e",
        "rule_level": 1,
        "source_type": "pdf_layout_visual",
        "font_size_max": 22.0,
        "visual_heading_score": 5.5,
        "bold_signal": True,
    }])

    prompt = messages[1]["content"]
    assert "font_size_max" in prompt
    assert "visual_heading_score" in prompt
    assert "bold_signal" in prompt
    assert "pdf_layout_visual" in prompt


def test_visual_level_normalization_aligns_main_pdf_headings(tmp_path):
    load_operator_main(OPERATOR_DIR)
    gen_annotator = sys.modules["gen_annotator"]
    annotator = _dummy_annotator(gen_annotator, tmp_path)
    candidates = [
        {"title": "\u62a5\u544a\u8bf4\u660e", "source_type": "pdf_layout_visual", "font_size_max": 22.0, "visual_heading_score": 5.5},
        {"title": "\u9886\u5bfc\u81f4\u8f9e", "source_type": "pdf_layout_visual", "font_size_max": 22.0, "visual_heading_score": 5.5},
        {"title": "ESG \u7ba1\u7406", "source_type": "pdf_layout_visual", "font_size_max": 22.0, "visual_heading_score": 5.5},
    ]
    titles = [
        {"title": "\u62a5\u544a\u8bf4\u660e", "level": 1},
        {"title": "\u9886\u5bfc\u81f4\u8f9e", "level": 2},
        {"title": "ESG \u7ba1\u7406", "level": 2},
    ]

    normalized = annotator.normalize_visual_heading_levels(titles, candidates)

    assert [item["level"] for item in normalized] == [1, 1, 1]


def test_visual_level_normalization_keeps_separate_font_groups(tmp_path):
    load_operator_main(OPERATOR_DIR)
    gen_annotator = sys.modules["gen_annotator"]
    annotator = _dummy_annotator(gen_annotator, tmp_path)
    candidates = [
        {"title": "\u62a5\u544a\u8bf4\u660e", "source_type": "pdf_layout_visual", "font_size_max": 22.0, "visual_heading_score": 5.5},
        {"title": "\u7f16\u5236\u8303\u56f4", "source_type": "pdf_layout_visual", "font_size_max": 14.0, "visual_heading_score": 4.8},
        {"title": "\u6c47\u62a5\u539f\u5219", "source_type": "pdf_layout_visual", "font_size_max": 14.0, "visual_heading_score": 4.8},
    ]
    titles = [
        {"title": "\u62a5\u544a\u8bf4\u660e", "level": 1},
        {"title": "\u7f16\u5236\u8303\u56f4", "level": 2},
        {"title": "\u6c47\u62a5\u539f\u5219", "level": 3},
    ]

    normalized = annotator.normalize_visual_heading_levels(titles, candidates)

    assert normalized[0]["level"] == 1
    assert normalized[1]["level"] == 2
    assert normalized[2]["level"] == 2


def test_visual_level_normalization_skips_non_visual_candidates(tmp_path):
    load_operator_main(OPERATOR_DIR)
    gen_annotator = sys.modules["gen_annotator"]
    annotator = _dummy_annotator(gen_annotator, tmp_path)
    candidates = [
        {"title": "\u62a5\u544a\u8bf4\u660e", "source_type": "text", "font_size_max": 22.0, "visual_heading_score": 5.5},
        {"title": "\u9886\u5bfc\u81f4\u8f9e", "source_type": "pdf_layout_visual", "font_size_max": 22.0, "visual_heading_score": 3.0},
    ]
    titles = [
        {"title": "\u62a5\u544a\u8bf4\u660e", "level": 1},
        {"title": "\u9886\u5bfc\u81f4\u8f9e", "level": 2},
    ]

    normalized = annotator.normalize_visual_heading_levels(titles, candidates)

    assert [item["level"] for item in normalized] == [1, 2]


def test_preserve_weak_visual_titles_keeps_candidate_order(tmp_path):
    load_operator_main(OPERATOR_DIR)
    gen_annotator = sys.modules["gen_annotator"]
    annotator = _dummy_annotator(gen_annotator, tmp_path)
    titles = [
        {"title": "\u9886\u5bfc\u81f4\u8f9e", "level": 1},
        {"title": "ESG \u7ba1\u7406", "level": 1},
    ]
    candidates = [
        {"title": "\u9886\u5bfc\u81f4\u8f9e", "source_type": "pdf_layout_visual", "visual_heading_score": 5.5},
        {"title": "\u8463\u4e8b\u4f1aESG \u7ba1\u6cbb\u53ca\u76d1\u7763", "source_type": "pdf_layout_weak_visual", "rule_level": 2, "visual_heading_score": 1.5},
        {"title": "ESG \u7ba1\u7406", "source_type": "pdf_layout_visual", "visual_heading_score": 5.5},
    ]

    merged = annotator.preserve_weak_visual_titles(titles, candidates)

    assert [item["title"] for item in merged] == [
        "\u9886\u5bfc\u81f4\u8f9e",
        "\u8463\u4e8b\u4f1aESG \u7ba1\u6cbb\u53ca\u76d1\u7763",
        "ESG \u7ba1\u7406",
    ]
    assert merged[1]["level"] == 2


def test_preserve_weak_visual_titles_keeps_reserved_vl_page(tmp_path):
    load_operator_main(OPERATOR_DIR)
    gen_annotator = sys.modules["gen_annotator"]
    annotator = _dummy_annotator(gen_annotator, tmp_path)
    titles = [{"title": "\u793e\u4f1a\u7bc7", "level": 1}]
    candidates = [
        {"title": "\u793e\u4f1a\u7bc7", "source_type": "jsonl_heading", "visual_heading_score": 6.0},
        {"title": "\u7eff\u8272\u79df\u8d41", "source_type": "vl_page", "rule_level": 1, "page_number": 31},
    ]

    merged = annotator.preserve_weak_visual_titles(titles, candidates)

    assert [item["title"] for item in merged] == ["\u793e\u4f1a\u7bc7", "\u7eff\u8272\u79df\u8d41"]
    assert merged[1]["level"] == 2


def test_match_and_rename_section_skips_unmatched_titles(monkeypatch, tmp_path):
    load_operator_main(OPERATOR_DIR)
    gen_annotator = sys.modules["gen_annotator"]
    annotator = _dummy_annotator(gen_annotator, tmp_path)
    annotator.useful_llm_response = [
        {"title": "\u672a\u51fa\u73b0\u7684\u6807\u9898", "level": 1},
        {"title": "\u5173\u4e8e\u6211\u4eec", "level": 1},
    ]
    annotator.text_splits = [
        {"text": "\u5173\u4e8e\u6211\u4eec", "kind": "title"},
        {"text": "\u516c\u53f8\u7b80\u4ecb\u6b63\u6587", "kind": "body"},
    ]

    annotator.match_and_rename_section()

    assert annotator.annotate_result[0] == {"content": "\u5173\u4e8e\u6211\u4eec", "level": 1}
    assert annotator.annotate_result[1] == {"content": "\u516c\u53f8\u7b80\u4ecb\u6b63\u6587", "level": "para"}


def test_insert_document_title_record_deduplicates_first_item(tmp_path):
    load_operator_main(OPERATOR_DIR)
    gen_annotator = sys.modules["gen_annotator"]
    annotator = _dummy_annotator(gen_annotator, tmp_path)
    annotator.document_title = "年度报告"
    annotator.annotate_result = [
        {"content": "年度报告", "level": "para"},
        {"content": "一、概述", "level": 1},
    ]

    annotator.insert_document_title_record()
    annotator.insert_document_title_record()

    assert annotator.annotate_result[0] == {"content": "年度报告", "level": "title"}
    assert [item["content"] for item in annotator.annotate_result].count("年度报告") == 1


def test_pdf_layout_does_not_merge_two_short_title_lines(tmp_path):
    load_operator_main(OPERATOR_DIR)
    pdf_layout = sys.modules["pdf_layout"]

    repaired, merged_count = pdf_layout.repair_internal_line_breaks("\u8463\u4e8b\u957f\u81f4\u8f9e\n\u884c\u957f\u81f4\u8f9e")

    assert repaired == "\u8463\u4e8b\u957f\u81f4\u8f9e\n\u884c\u957f\u81f4\u8f9e"
    assert merged_count == 0


def test_pdf_layout_noise_helpers(tmp_path):
    load_operator_main(OPERATOR_DIR)
    pdf_layout = sys.modules["pdf_layout"]

    assert pdf_layout.is_page_number_text("12") is True
    assert pdf_layout.is_page_number_text("12/64") is True
    assert pdf_layout.is_vertical_decoration_text("A\nB\nC\nD") is True
    assert pdf_layout.is_vertical_decoration_text("normal paragraph text") is False


def test_sanitize_xml_text_removes_control_chars(tmp_path):
    load_operator_main(OPERATOR_DIR)
    annotator_rules = sys.modules["annotator_rules"]

    assert annotator_rules.sanitize_xml_text("a\x07b") == "ab"
    assert annotator_rules.sanitize_xml_text("a\nb\tc\rd") == "a\nb\tc\rd"
    assert annotator_rules.sanitize_xml_text(None) == ""


def test_json_to_docx_sanitizes_illegal_xml_chars(tmp_path):
    load_operator_main(OPERATOR_DIR)
    annotator_rules = sys.modules["annotator_rules"]
    output_path = tmp_path / "illegal_xml_chars.docx"
    data = [
        {"level": "title", "content": "测试标题\x07"},
        {"level": "para", "content": "a\x07b\nc\t d"},
        {"level": "para", "content": "\x07"},
    ]

    annotator_rules.json_to_docx(data, str(output_path))

    assert output_path.exists()
    assert output_path.stat().st_size > 0


def test_llm_candidate_filter_caps_noisy_candidates(tmp_path):
    load_operator_main(OPERATOR_DIR)
    gen_annotator = sys.modules["gen_annotator"]
    annotator = _dummy_annotator(gen_annotator, tmp_path)
    candidates = [{"title": f"这是第{i}个普通正文候选，包含较长说明文字。", "rule_level": 1} for i in range(1400)]
    candidates.extend([
        {"title": "一、重要事项", "rule_level": 1},
        {"title": "（一）产品概况", "rule_level": 2},
        {"title": "1.1 投资范围", "rule_level": 2},
        {"title": "一、重要事项", "rule_level": 1},
    ])

    selected = annotator.prepare_llm_candidates(candidates)
    selected_titles = [item["title"] for item in selected]

    assert len(selected) == gen_annotator.LLM_CANDIDATE_LIMIT
    assert "一、重要事项" in selected_titles
    assert "（一）产品概况" in selected_titles
    assert "1.1 投资范围" in selected_titles
    assert selected_titles.count("一、重要事项") == 1


def test_run_text_strategy_uses_filtered_candidates_for_llm_and_fallback(monkeypatch, tmp_path):
    load_operator_main(OPERATOR_DIR)
    gen_annotator = sys.modules["gen_annotator"]
    annotator = _dummy_annotator(gen_annotator, tmp_path)
    candidates = [{"title": f"正文候选{i}", "rule_level": 1} for i in range(500)]
    llm_counts: list[int] = []
    fallback_counts: list[int] = []

    monkeypatch.setattr(annotator, "request_title_hierarchy_llm", lambda items: llm_counts.append(len(items)) or [])
    monkeypatch.setattr(
        annotator,
        "apply_rule_fallback_levels",
        lambda items: fallback_counts.append(len(items)) or [{"title": "正文候选0", "level": 1}],
    )
    monkeypatch.setattr(annotator, "build_outline_tree_from_candidates", lambda titles: [])
    monkeypatch.setattr(annotator, "extract_sections", lambda structured_lines=None: [])
    monkeypatch.setattr(annotator, "match_and_rename_section", lambda: None)
    monkeypatch.setattr(annotator, "rename_titles", lambda: [])
    monkeypatch.setattr(annotator, "finalize_output", lambda: True)

    assert annotator.run_text_or_candidate_strategy(candidates) is True
    assert llm_counts == [gen_annotator.LLM_CANDIDATE_LIMIT]
    assert fallback_counts == [gen_annotator.LLM_CANDIDATE_LIMIT]


def test_catalog_rules_mark_catalog_lines(tmp_path):
    load_operator_main(OPERATOR_DIR)
    annotator_rules = sys.modules["annotator_rules"]
    text = "\n".join([
        "目录",
        "一、产品概况 ...... 1",
        "二、风险揭示\t3",
        "三、费用说明 8",
        "普通正文第一行",
        "普通正文第二行",
        "一、产品概况",
    ])

    lines, meta = annotator_rules.mark_catalog_lines(text, ["一、产品概况", "二、风险揭示", "三、费用说明"])

    assert meta["catalog_count"] == 4
    assert meta["start_reason"] == "catalog_heading"
    assert [item["kind"] for item in lines[:4]] == ["catalog", "catalog", "catalog", "catalog"]
    assert lines[4]["kind"] == "body"
    assert lines[-1]["kind"] == "body"


def test_catalog_rules_do_not_mark_plain_body(tmp_path):
    load_operator_main(OPERATOR_DIR)
    annotator_rules = sys.modules["annotator_rules"]
    text = "\n".join([
        "一、产品概况",
        "这里是正文内容，不是目录页。",
        "二、风险揭示",
    ])

    lines, meta = annotator_rules.mark_catalog_lines(text, ["一、产品概况", "二、风险揭示"])

    assert meta["catalog_count"] == 0
    assert all(item["kind"] == "body" for item in lines)


def test_fallback_strategy_passes_catalog_aware_lines(monkeypatch, tmp_path):
    load_operator_main(OPERATOR_DIR)
    gen_annotator = sys.modules["gen_annotator"]
    annotator = _dummy_annotator(gen_annotator, tmp_path)
    annotator.parsed_file_str = "\n".join([
        "目录",
        "一、产品概况 ...... 1",
        "二、风险揭示\t3",
        "普通正文第一行",
        "普通正文第二行",
        "一、产品概况",
        "产品正文",
    ])
    received: list[list[dict[str, str]]] = []

    monkeypatch.setattr(
        annotator,
        "request_title_hierarchy_llm",
        lambda items: [{"title": "一、产品概况", "level": 1}, {"title": "二、风险揭示", "level": 1}],
    )
    monkeypatch.setattr(
        annotator,
        "build_outline_tree_from_candidates",
        lambda titles: setattr(annotator, "useful_llm_response", titles) or [],
    )
    monkeypatch.setattr(annotator, "extract_sections", lambda structured_lines=None: received.append(structured_lines or []) or [])
    monkeypatch.setattr(annotator, "match_and_rename_section", lambda: None)
    monkeypatch.setattr(annotator, "rename_titles", lambda: [])
    monkeypatch.setattr(annotator, "finalize_output", lambda: True)

    assert annotator.run_text_or_candidate_strategy([{"title": "一、产品概况", "rule_level": 1}]) is True
    assert received
    assert [item["kind"] for item in received[0][:3]] == ["catalog", "catalog", "catalog"]
    assert received[0][3]["kind"] == "body"


def test_llm_request_error_logs_response_preview(monkeypatch, capsys, tmp_path):
    load_operator_main(OPERATOR_DIR)
    gen_annotator = sys.modules["gen_annotator"]
    annotator = _dummy_annotator(gen_annotator, tmp_path)
    annotator.validate_runtime_config = lambda require_llm=False, require_vl=False: True
    annotator.get_config_value = lambda section, key: "mock-model" if key == "model" else "http://mock-llm"
    annotator.get_config_int = lambda section, key: 1
    annotator.build_llm_messages = lambda candidates: [{"role": "user", "content": "test"}]

    class MockHttpError(Exception):
        pass

    error = MockHttpError("400 Client Error")
    error.response = type("MockResponse", (), {"text": "bad request detail"})()
    monkeypatch.setattr(
        gen_annotator,
        "post_json_with_retry",
        lambda endpoint, payload, headers, timeout: (_ for _ in ()).throw(error),
    )

    result = annotator.request_title_hierarchy_llm([{"title": "一、标题", "rule_level": 1}])

    assert result == []
    assert "bad request detail" in capsys.readouterr().out
