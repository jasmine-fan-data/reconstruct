"""data_transformer automated tests.

Design doc: docs/第四阶段/operators_design_v4.md 3.4.5
Run: uv run pytest operators_test/data_transformer_1_0_0/test_operator.py -v
"""

from __future__ import annotations

from pathlib import Path

import pytest

from operators_test.utils import assert_response_shape, load_operator_main, operator_dir, output_param_ids


ROOT_DIR = Path(__file__).resolve().parents[2]
OPERATOR_DIR = operator_dir("data_transformer_1_0_0", ROOT_DIR)


# ---- 参数校验 ----
def test_input_data_missing_returns_400():
    main = load_operator_main(OPERATOR_DIR)
    result = main.run({"transform_type": "str_to_json", "transform_config": "{}"})
    assert result["code"] == 400
    assert "input_data" in result["msg"].lower()


def test_llm_path_without_llm_service_returns_400():
    main = load_operator_main(OPERATOR_DIR)
    result = main.run(
        {
            "input_data": "hello",
            "transform_type": "unknown_xxx",
            "custom_prompt": "turn into list",
        }
    )
    assert result["code"] == 400
    assert "llm_service" in result["msg"].lower()


# ---- 核心业务规则（内置转换）----
def test_str_to_json_returns_normalized_json():
    main = load_operator_main(OPERATOR_DIR)
    result = main.run(
        {
            "input_data": '{"a":1,"b":"中文"}',
            "transform_type": "str_to_json",
            "transform_config": '{"indent": 2, "ensure_ascii": false}',
        }
    )
    assert result["code"] == 200
    assert "output_data" in result["data"]
    out = result["data"]["output_data"]
    assert "中文" in out or "\\u" in out
    assert "a" in out and "b" in out


def test_json_to_xml_returns_xml_string():
    main = load_operator_main(OPERATOR_DIR)
    result = main.run(
        {
            "input_data": '{"root":{"item":"value"}}',
            "transform_type": "json_to_xml",
            "transform_config": "{}",
        }
    )
    assert result["code"] == 200
    assert "<" in result["data"]["output_data"] and ">" in result["data"]["output_data"]


def test_base64_encode_decode_roundtrip():
    main = load_operator_main(OPERATOR_DIR)
    enc = main.run(
        {"input_data": "hello", "transform_type": "base64_encode", "transform_config": "{}"}
    )
    assert enc["code"] == 200
    dec = main.run(
        {"input_data": enc["data"]["output_data"], "transform_type": "base64_decode", "transform_config": "{}"}
    )
    assert dec["code"] == 200
    assert dec["data"]["output_data"] == "hello"


# ---- 异常处理 ----
def test_xml_parse_error_returns_500():
    main = load_operator_main(OPERATOR_DIR)
    result = main.run(
        {"input_data": "<bad>xml", "transform_type": "xml_to_json", "transform_config": "{}"}
    )
    assert result["code"] == 500
    assert "XML" in result["msg"] or "parse" in result["msg"].lower() or result["data"] == {}


# ---- 输出与文档对齐 ----
def test_output_keys_match_operator_yml(monkeypatch):
    main = load_operator_main(OPERATOR_DIR)
    monkeypatch.setattr(main, "transform", lambda *a, **k: "ok")
    monkeypatch.setattr(main, "llm_transform", lambda *a, **k: "ok")
    result = main.run(
        {"input_data": "x", "transform_type": "str_to_json", "transform_config": "{}"}
    )
    assert result["code"] == 200
    assert sorted(result["data"].keys()) == sorted(output_param_ids(OPERATOR_DIR))
