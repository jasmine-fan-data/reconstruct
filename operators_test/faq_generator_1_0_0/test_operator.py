"""faq_generator automated tests.

Design doc: docs/第四阶段/operators_design_v4.md 3.4.19
Run: uv run pytest operators_test/faq_generator_1_0_0/test_operator.py -v
"""

from __future__ import annotations

from pathlib import Path

import pytest

from operators_test.utils import assert_response_shape, load_operator_main, operator_dir, output_param_ids


ROOT_DIR = Path(__file__).resolve().parents[2]
OPERATOR_DIR = operator_dir("faq_generator_1_0_0", ROOT_DIR)

_LLM_SERVICE = {"base_url": "https://example.com", "api_key": "sk", "model_name": "demo"}
_VALID_USR_PROMPT = "请根据以下内容生成问答：{{content}}"


# ---- 参数校验 ----
def test_corpus_list_empty_returns_400():
    main = load_operator_main(OPERATOR_DIR)
    result = main.run(
        {
            "corpus_list": [],
            "usr_prompt": _VALID_USR_PROMPT,
            "words_per_qa": 500,
            "llm_service": _LLM_SERVICE,
        }
    )
    assert result["code"] == 400
    assert "corpus_list" in result["msg"].lower() or "非空" in result["msg"]


def test_corpus_list_item_empty_corpus_returns_400():
    main = load_operator_main(OPERATOR_DIR)
    result = main.run(
        {
            "corpus_list": [{"corpus": ""}],
            "usr_prompt": _VALID_USR_PROMPT,
            "words_per_qa": 500,
            "llm_service": _LLM_SERVICE,
        }
    )
    assert result["code"] == 400
    assert "corpus" in result["msg"].lower()


def test_llm_service_missing_field_returns_400():
    main = load_operator_main(OPERATOR_DIR)
    result = main.run(
        {
            "corpus_list": [{"corpus": "test"}],
            "usr_prompt": _VALID_USR_PROMPT,
            "words_per_qa": 500,
            "llm_service": {"base_url": "", "api_key": "sk", "model_name": "demo"},
        }
    )
    assert result["code"] == 400
    assert "llm_service" in result["msg"].lower() or "base_url" in result["msg"].lower()


def test_usr_prompt_missing_content_placeholder_returns_400():
    main = load_operator_main(OPERATOR_DIR)
    result = main.run(
        {
            "corpus_list": [{"corpus": "test"}],
            "usr_prompt": "no placeholder here",
            "words_per_qa": 500,
            "llm_service": _LLM_SERVICE,
        }
    )
    assert result["code"] == 400
    assert "usr_prompt" in result["msg"].lower() or "{{content}}" in result["msg"]


def test_words_per_qa_invalid_returns_400():
    main = load_operator_main(OPERATOR_DIR)
    result = main.run(
        {
            "corpus_list": [{"corpus": "test"}],
            "usr_prompt": _VALID_USR_PROMPT,
            "words_per_qa": 0,
            "llm_service": _LLM_SERVICE,
        }
    )
    assert result["code"] == 400
    assert "words_per_qa" in result["msg"].lower() or "大于" in result["msg"]


# ---- 异常处理（monkeypatch）----
def test_llm_service_error_maps_to_501(monkeypatch):
    main = load_operator_main(OPERATOR_DIR)

    def raise_llm_error(**kwargs):
        raise main.LLMServiceError(message="大模型调用失败", detail="timeout")

    monkeypatch.setattr(main, "generate_faq", raise_llm_error)
    result = main.run(
        {
            "corpus_list": [{"corpus": "test"}],
            "usr_prompt": _VALID_USR_PROMPT,
            "words_per_qa": 500,
            "llm_service": _LLM_SERVICE,
        }
    )
    assert result["code"] == 501


# ---- 输出与文档对齐 ----
def test_output_keys_match_operator_yml(monkeypatch):
    main = load_operator_main(OPERATOR_DIR)
    monkeypatch.setattr(main, "generate_faq", lambda **kwargs: {"knowledge_items": []})
    result = main.run(
        {
            "corpus_list": [{"corpus": "test"}],
            "usr_prompt": _VALID_USR_PROMPT,
            "words_per_qa": 500,
            "llm_service": _LLM_SERVICE,
        }
    )
    assert result["code"] == 200
    assert sorted(result["data"].keys()) == sorted(output_param_ids(OPERATOR_DIR))
