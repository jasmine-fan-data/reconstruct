"""entity_normalizer automated tests.

Design doc: docs/第四阶段/operators_design_v4.md 3.4.1
Run: uv run pytest operators_test/entity_normalizer_1_0_0/test_operator.py -v
"""

from __future__ import annotations

from pathlib import Path

import pytest

from operators_test.utils import assert_response_shape, load_operator_main, operator_dir, output_param_ids


ROOT_DIR = Path(__file__).resolve().parents[2]
OPERATOR_DIR = operator_dir("entity_normalizer_1_0_0", ROOT_DIR)


# ---- 参数校验 ----
def test_entities_empty_returns_400():
    main = load_operator_main(OPERATOR_DIR)
    result = main.run(
        {"entities": "", "entity_type": "org", "scene": "ncma_index"}
    )
    assert result["code"] == 400
    assert "entities" in result["msg"].lower() or "不能为空" in result["msg"]


def test_entity_type_invalid_returns_400():
    main = load_operator_main(OPERATOR_DIR)
    result = main.run(
        {"entities": "浦发银行", "entity_type": "unknown_type", "scene": "ncma_index"}
    )
    assert result["code"] == 400
    assert "entity_type" in result["msg"].lower() or "非法" in result["msg"]


def test_scene_empty_returns_400():
    main = load_operator_main(OPERATOR_DIR)
    result = main.run(
        {"entities": "浦发银行", "entity_type": "bank", "scene": ""}
    )
    assert result["code"] == 400
    assert "scene" in result["msg"].lower() or "不能为空" in result["msg"]


# ---- 核心业务规则 ----
def test_success_returns_normalized_list():
    main = load_operator_main(OPERATOR_DIR)
    result = main.run(
        {"entities": "浦发银行", "entity_type": "bank", "scene": "tj_ty_index"}
    )
    assert_response_shape(result)
    assert result["code"] == 200
    assert "normalized" in result["data"]
    normalized = result["data"]["normalized"]
    assert isinstance(normalized, list)
    for item in normalized:
        assert "name" in item
        assert "id" in item


def test_unknown_entity_keeps_empty_id():
    main = load_operator_main(OPERATOR_DIR)
    result = main.run(
        {"entities": "完全不存在的机构名", "entity_type": "org", "scene": "ncma_index"}
    )
    assert result["code"] == 200
    normalized = result["data"]["normalized"]
    assert len(normalized) >= 1
    assert normalized[0]["name"] == "完全不存在的机构名"
    assert normalized[0]["id"] == ""


# ---- 异常处理 ----
def test_runtime_exception_returns_500(monkeypatch):
    main = load_operator_main(OPERATOR_DIR)

    def raise_error(*args, **kwargs):
        raise RuntimeError("simulated error")

    monkeypatch.setattr(main, "normalize_entities", raise_error)
    result = main.run(
        {"entities": "浦发银行", "entity_type": "bank", "scene": "tj_ty_index"}
    )
    assert result["code"] == 500
    assert result["data"] == {} or "normalized" not in (result.get("data") or {})


# ---- 输出与文档对齐 ----
def test_output_keys_match_operator_yml():
    main = load_operator_main(OPERATOR_DIR)
    result = main.run(
        {"entities": "浦发银行", "entity_type": "bank", "scene": "tj_ty_index"}
    )
    assert result["code"] == 200
    assert sorted(result["data"].keys()) == sorted(output_param_ids(OPERATOR_DIR))
