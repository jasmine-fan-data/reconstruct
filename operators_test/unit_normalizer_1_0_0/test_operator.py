"""unit_normalizer automated tests.

Design doc: docs/第四阶段/operators_design_v4.md 3.4.3
Run: uv run pytest operators_test/unit_normalizer_1_0_0/test_operator.py -v
"""

from __future__ import annotations

from pathlib import Path

import pytest

from operators_test.utils import assert_response_shape, load_operator_main, operator_dir, output_param_ids


ROOT_DIR = Path(__file__).resolve().parents[2]
OPERATOR_DIR = operator_dir("unit_normalizer_1_0_0", ROOT_DIR)


# ---- 参数校验 ----
def test_index_value_empty_returns_400():
    main = load_operator_main(OPERATOR_DIR)
    result = main.run({"index_value": "", "meter": "无", "meter_type": "元"})
    assert result["code"] == 400
    assert "index_value" in result["msg"].lower() or "不能为空" in result["msg"]


def test_meter_invalid_returns_400():
    main = load_operator_main(OPERATOR_DIR)
    result = main.run({"index_value": "100", "meter": "非法单位", "meter_type": "元"})
    assert result["code"] == 400
    assert "meter" in result["msg"].lower() or "非法" in result["msg"]


def test_meter_type_invalid_returns_400():
    main = load_operator_main(OPERATOR_DIR)
    result = main.run({"index_value": "100", "meter": "无", "meter_type": "非法类型"})
    assert result["code"] == 400
    assert "meter_type" in result["msg"].lower() or "非法" in result["msg"]


# ---- 核心业务规则 ----
def test_yuan_auto_scale_returns_formatted():
    main = load_operator_main(OPERATOR_DIR)
    result = main.run({"index_value": "123456789", "meter": "无", "meter_type": "元"})
    assert result["code"] == 200
    assert "normalized" in result["data"]
    s = result["data"]["normalized"]
    assert isinstance(s, str)
    assert "亿" in s or "万" in s or "元" in s


def test_percentage_decimal_scaled():
    main = load_operator_main(OPERATOR_DIR)
    result = main.run({"index_value": "0.853", "meter": "无", "meter_type": "百分比"})
    assert result["code"] == 200
    assert "%" in result["data"]["normalized"]


def test_household_suffix():
    main = load_operator_main(OPERATOR_DIR)
    result = main.run({"index_value": "1200", "meter": "无", "meter_type": "户数"})
    assert result["code"] == 200
    assert "户" in result["data"]["normalized"]


# ---- 异常处理 ----
def test_non_numeric_index_value_returns_500():
    main = load_operator_main(OPERATOR_DIR)
    result = main.run({"index_value": "abc", "meter": "无", "meter_type": "元"})
    assert result["code"] == 500
    assert "normalized" in result["data"]


# ---- 输出与文档对齐 ----
def test_output_keys_match_operator_yml():
    main = load_operator_main(OPERATOR_DIR)
    result = main.run({"index_value": "1234", "meter": "无", "meter_type": "元"})
    assert result["code"] == 200
    assert sorted(result["data"].keys()) == sorted(output_param_ids(OPERATOR_DIR))
