"""structured_extractor automated tests.

Design doc: docs/第四阶段/operators_design_v4.md 3.4.2
Run: uv run pytest operators_test/structured_extractor_1_0_0/test_operator.py -v
"""

from __future__ import annotations

from pathlib import Path

import pytest

from operators_test.utils import assert_response_shape, load_operator_main, operator_dir, output_param_ids


ROOT_DIR = Path(__file__).resolve().parents[2]
OPERATOR_DIR = operator_dir("structured_extractor_1_0_0", ROOT_DIR)

_MINIMAL_SCHEMA = [{"field_name": "f1", "field_type": "string", "field_desc": "", "required": False}]
_LLM_SERVICE = {"base_url": "https://example.com", "api_key": "sk", "model_name": "demo"}


# ---- 参数校验 ----
def test_content_too_long_returns_400():
    main = load_operator_main(OPERATOR_DIR)
    result = main.run(
        {
            "content": "a" * 12001,
            "schema": _MINIMAL_SCHEMA,
            "extraction_mode": "strict",
            "custom_prompt": "",
            "llm_service": _LLM_SERVICE,
        }
    )
    assert result["code"] == 400
    assert "content" in result["msg"].lower() or "长度" in result["msg"] or "超限" in result["msg"]


def test_content_empty_returns_400():
    main = load_operator_main(OPERATOR_DIR)
    result = main.run(
        {
            "content": "   ",
            "schema": _MINIMAL_SCHEMA,
            "extraction_mode": "strict",
            "custom_prompt": "",
            "llm_service": _LLM_SERVICE,
        }
    )
    assert result["code"] == 400
    assert "content" in result["msg"].lower()


def test_schema_empty_returns_400():
    main = load_operator_main(OPERATOR_DIR)
    result = main.run(
        {
            "content": "test",
            "schema": [],
            "extraction_mode": "strict",
            "custom_prompt": "",
            "llm_service": _LLM_SERVICE,
        }
    )
    assert result["code"] == 400
    assert "schema" in result["msg"].lower()


def test_extraction_mode_invalid_returns_400():
    main = load_operator_main(OPERATOR_DIR)
    result = main.run(
        {
            "content": "test",
            "schema": _MINIMAL_SCHEMA,
            "extraction_mode": "bad_mode",
            "custom_prompt": "",
            "llm_service": _LLM_SERVICE,
        }
    )
    assert result["code"] == 400
    assert "extraction_mode" in result["msg"].lower() or "非法" in result["msg"]


def test_llm_service_missing_base_url_returns_400():
    main = load_operator_main(OPERATOR_DIR)
    result = main.run(
        {
            "content": "test",
            "schema": _MINIMAL_SCHEMA,
            "extraction_mode": "strict",
            "custom_prompt": "",
            "llm_service": {"base_url": "", "api_key": "sk", "model_name": "demo"},
        }
    )
    assert result["code"] == 400
    assert "llm_service" in result["msg"].lower() or "base_url" in result["msg"]


# ---- 异常处理（monkeypatch 模拟，不调真实 LLM）----
def test_llm_service_error_maps_to_501(monkeypatch):
    main = load_operator_main(OPERATOR_DIR)

    def raise_llm_error(**kwargs):
        raise main.LLMServiceError(message="LLM服务调用失败", detail="timeout")

    monkeypatch.setattr(main, "extract_structured", raise_llm_error)
    result = main.run(
        {"content": "test", "schema": _MINIMAL_SCHEMA, "extraction_mode": "strict", "custom_prompt": "", "llm_service": _LLM_SERVICE}
    )
    assert result["code"] == 501
    assert "timeout" in result["msg"] or "LLM" in result["msg"]


def test_result_parse_error_maps_to_502(monkeypatch):
    main = load_operator_main(OPERATOR_DIR)

    def raise_parse_error(**kwargs):
        raise main.ResultParseError(message="提取结果不是合法 JSON", detail="bad json")

    monkeypatch.setattr(main, "extract_structured", raise_parse_error)
    result = main.run(
        {"content": "test", "schema": _MINIMAL_SCHEMA, "extraction_mode": "strict", "custom_prompt": "", "llm_service": _LLM_SERVICE}
    )
    assert result["code"] == 502
    assert "bad json" in result["msg"] or "解析" in result["msg"]


def test_business_error_maps_to_500(monkeypatch):
    main = load_operator_main(OPERATOR_DIR)

    def raise_business_error(**kwargs):
        raise main.StructuredExtractorError(message="业务错误", detail="demo error")

    monkeypatch.setattr(main, "extract_structured", raise_business_error)
    result = main.run(
        {"content": "test", "schema": _MINIMAL_SCHEMA, "extraction_mode": "strict", "custom_prompt": "", "llm_service": _LLM_SERVICE}
    )
    assert result["code"] == 500


# ---- 输出与文档对齐 ----
def test_success_output_keys_match_operator_yml(monkeypatch):
    main = load_operator_main(OPERATOR_DIR)
    fake_data = {
        "extracted_fields": [{"field_name": "f1", "value": "v1", "found": "true"}],
        "extracted_json": '{"f1":"v1"}',
    }
    monkeypatch.setattr(main, "extract_structured", lambda **kwargs: fake_data)

    result = main.run(
        {"content": "test", "schema": _MINIMAL_SCHEMA, "extraction_mode": "strict", "custom_prompt": "", "llm_service": _LLM_SERVICE}
    )
    assert result["code"] == 200
    assert sorted(result["data"].keys()) == sorted(output_param_ids(OPERATOR_DIR))
