"""knowledge_generator automated tests.

Design doc: docs/第四阶段/operators_design_v4.md 3.4.18
Run: uv run pytest operators_test/knowledge_generator_1_0_0/test_operator.py -v
"""

from __future__ import annotations

from pathlib import Path

import pytest

from operators_test.utils import assert_response_shape, load_operator_main, operator_dir, output_param_ids


ROOT_DIR = Path(__file__).resolve().parents[2]
OPERATOR_DIR = operator_dir("knowledge_generator_1_0_0", ROOT_DIR)

_SAMPLE_TEXT = "第一章 总则\n本制度用于规范知识点加工流程。\n第一条 适用范围\n本制度适用于金融问答。"
_LLM_SERVICE = {
    "base_url": "https://example.com",
    "api_key": "sk",
    "model_name": "demo",
}


# ---- 参数校验 ----
def test_raw_text_empty_returns_400():
    main = load_operator_main(OPERATOR_DIR)
    result = main.run(
        {
            "raw_text": "",
            "extract_strategy": "简单切分",
            "max_corpus_size": 100,
            "max_content_size": 50,
        }
    )
    assert result["code"] == 400
    assert "raw_text" in result["msg"].lower() or "不能为空" in result["msg"]


def test_raw_text_over_limit_returns_400():
    main = load_operator_main(OPERATOR_DIR)
    result = main.run(
        {
            "raw_text": "a" * 50001,
            "extract_strategy": "简单切分",
            "max_corpus_size": 100,
            "max_content_size": 50,
        }
    )
    assert result["code"] == 400
    assert "raw_text" in result["msg"].lower() or "长度" in result["msg"] or "超限" in result["msg"]


def test_extract_strategy_invalid_returns_400():
    main = load_operator_main(OPERATOR_DIR)
    result = main.run(
        {
            "raw_text": _SAMPLE_TEXT,
            "extract_strategy": "非法策略",
            "max_corpus_size": 100,
            "max_content_size": 50,
        }
    )
    assert result["code"] == 400
    assert "extract_strategy" in result["msg"].lower() or "仅支持" in result["msg"]


def test_max_content_size_gt_max_corpus_size_returns_400():
    main = load_operator_main(OPERATOR_DIR)
    result = main.run(
        {
            "raw_text": _SAMPLE_TEXT,
            "extract_strategy": "简单切分",
            "max_corpus_size": 50,
            "max_content_size": 100,
        }
    )
    assert result["code"] == 400
    assert "max_content_size" in result["msg"].lower() or "max_corpus" in result["msg"].lower()


def test_llm_strategy_without_llm_service_returns_400():
    main = load_operator_main(OPERATOR_DIR)
    result = main.run(
        {
            "raw_text": _SAMPLE_TEXT,
            "extract_strategy": "摘要总结",
            "max_corpus_size": 100,
            "max_content_size": 50,
        }
    )
    assert result["code"] == 400
    assert "llm_service" in result["msg"].lower() or "不能为空" in result["msg"]


# ---- 核心业务规则 ----
def test_simple_split_no_llm_returns_knowledge_items():
    main = load_operator_main(OPERATOR_DIR)
    result = main.run(
        {
            "raw_text": _SAMPLE_TEXT,
            "extract_strategy": "简单切分",
            "max_corpus_size": 120,
            "max_content_size": 50,
        }
    )
    assert result["code"] == 200
    assert "knowledge_items" in result["data"]
    items = result["data"]["knowledge_items"]
    assert isinstance(items, list)
    for item in items:
        assert "content" in item
        assert "corpus" in item
        assert "gen_policy" in item
        assert item["gen_policy"] == "简单切分"


# ---- 异常处理（monkeypatch 模拟）----
def test_llm_service_error_maps_to_501(monkeypatch):
    main = load_operator_main(OPERATOR_DIR)

    def raise_llm_error(**kwargs):
        raise main.LLMServiceError(message="大模型调用失败", detail="timeout")

    monkeypatch.setattr(main, "generate_knowledge", raise_llm_error)
    result = main.run(
        {
            "raw_text": _SAMPLE_TEXT,
            "extract_strategy": "摘要总结",
            "max_corpus_size": 100,
            "max_content_size": 50,
            "llm_service": _LLM_SERVICE,
        }
    )
    assert result["code"] == 501


# ---- 输出与文档对齐 ----
def test_output_keys_match_operator_yml(monkeypatch):
    main = load_operator_main(OPERATOR_DIR)
    monkeypatch.setattr(main, "generate_knowledge", lambda **kwargs: {"knowledge_items": []})
    result = main.run(
        {
            "raw_text": _SAMPLE_TEXT,
            "extract_strategy": "简单切分",
            "max_corpus_size": 100,
            "max_content_size": 50,
        }
    )
    assert result["code"] == 200
    assert sorted(result["data"].keys()) == sorted(output_param_ids(OPERATOR_DIR))
