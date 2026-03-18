"""date_normalizer automated tests.

Design doc: docs/第四阶段/operators_design_v4.md 3.4.4
Run: uv run pytest operators_test/date_normalizer_1_0_0/test_operator.py -v
"""

from __future__ import annotations

from pathlib import Path

import pytest

from operators_test.utils import assert_response_shape, load_operator_main, operator_dir, output_param_ids


ROOT_DIR = Path(__file__).resolve().parents[2]
OPERATOR_DIR = operator_dir("date_normalizer_1_0_0", ROOT_DIR)


# ---- 参数校验 ----
def test_fallback_mode_invalid_returns_400():
    main = load_operator_main(OPERATOR_DIR)
    result = main.run({"dates": "20241231", "fallback_mode": "invalid_mode"})
    assert result["code"] == 400
    assert "fallback_mode" in result["msg"].lower() or "last_month_end" in result["msg"] or "fixed_date" in result["msg"]


def test_inputs_not_dict_returns_400():
    main = load_operator_main(OPERATOR_DIR)
    result = main.run("not a dict")
    assert result["code"] == 400


# ---- 核心业务规则 ----
def test_overflow_day_clamps_to_month_end():
    main = load_operator_main(OPERATOR_DIR)
    result = main.run({"dates": "20240231,20241130", "fallback_mode": "last_month_end"})
    assert result["code"] == 200
    normalized = result["data"]["normalized"]
    assert "20240229" in normalized
    assert "20241130" in normalized


def test_invalid_dates_filtered_preserves_valid():
    main = load_operator_main(OPERATOR_DIR)
    result = main.run({"dates": "invalid,20240930,20241301", "fallback_mode": "last_month_end"})
    assert result["code"] == 200
    normalized = result["data"]["normalized"]
    assert "20240930" in normalized
    assert "invalid" not in normalized


def test_empty_dates_uses_fallback():
    main = load_operator_main(OPERATOR_DIR)
    result = main.run({"dates": "", "fallback_mode": "last_month_end"})
    assert result["code"] == 200
    assert result["data"]["normalized"]
    assert len(result["data"]["normalized"]) == 8


def test_fixed_date_fallback():
    main = load_operator_main(OPERATOR_DIR)
    result = main.run({"dates": "", "fallback_mode": "fixed_date", "fallback_date": "20241231"})
    assert result["code"] == 200
    assert "20241231" in result["data"]["normalized"]


def test_invalid_fixed_date_falls_back_to_last_month_end():
    main = load_operator_main(OPERATOR_DIR)
    result = main.run({"dates": "", "fallback_mode": "fixed_date", "fallback_date": "bad"})
    assert result["code"] == 200
    assert result["data"]["normalized"]


# ---- 异常处理 ----
def test_runtime_exception_returns_500(monkeypatch):
    main = load_operator_main(OPERATOR_DIR)

    def raise_error(*args, **kwargs):
        raise RuntimeError("simulated")

    monkeypatch.setattr(main, "normalize_dates", raise_error)
    result = main.run({"dates": "20241231", "fallback_mode": "last_month_end"})
    assert result["code"] == 500
    assert result["data"] == {}


# ---- 输出与文档对齐 ----
def test_output_keys_match_operator_yml():
    main = load_operator_main(OPERATOR_DIR)
    result = main.run({"dates": "20241231", "fallback_mode": "last_month_end"})
    assert result["code"] == 200
    assert sorted(result["data"].keys()) == sorted(output_param_ids(OPERATOR_DIR))
