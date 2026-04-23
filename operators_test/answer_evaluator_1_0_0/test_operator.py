"""answer_evaluator_1_0_0 单元测试。

Run: uv run pytest operators_test/answer_evaluator_1_0_0/test_operator.py -v
"""

import json
import os
import sys
from unittest.mock import MagicMock, patch

import pytest

sys.path.insert(
    0,
    os.path.join(os.path.dirname(__file__), "..", "..", "operators_mock", "answer_evaluator_1_0_0"),
)

from core import build_evaluation_prompt, evaluate_answer, parse_llm_response
from main import _parse_candidate_docs, _validate, run


def _llm_service():
    return {
        "base_url": "http://fake/v1/chat/completions",
        "api_key": "sk-test",
        "model_name": "test-model",
    }


def _mock_llm_response(scores_json):
    mock_resp = MagicMock()
    mock_resp.status_code = 200
    mock_resp.json.return_value = {"choices": [{"message": {"content": json.dumps(scores_json)}}]}
    return mock_resp


def _scores(relevance=4, factual=5, completeness=4):
    return {
        "relevance_score": relevance,
        "relevance_reason": "切题",
        "factual_consistency_score": factual,
        "factual_consistency_reason": "一致",
        "completeness_score": completeness,
        "completeness_reason": "完整",
    }


def test_build_prompt_uses_custom_doc_chunk_field():
    prompt = build_evaluation_prompt(
        question="信用卡怎么提额？",
        answer="保持良好用卡记录。",
        candidate_docs=[{"chunk": "这是切片字段内容"}],
        doc_chunk_field="chunk",
    )
    assert "信用卡怎么提额？" in prompt
    assert "保持良好用卡记录。" in prompt
    assert "这是切片字段内容" in prompt


def test_parse_llm_response_accepts_code_block_and_clamps_scores():
    raw = (
        "```json\n"
        '{"relevance_score": 8, "relevance_reason": "很好", '
        '"factual_consistency_score": 0, "factual_consistency_reason": "无参考文档", '
        '"completeness_score": -1, "completeness_reason": "差"}'
        "\n```"
    )
    result = parse_llm_response(raw)
    assert result["relevance_score"] == 5
    assert result["factual_consistency_score"] == 0
    assert result["completeness_score"] == 1


def test_parse_llm_response_rejects_invalid_or_incomplete_json():
    assert parse_llm_response("这不是JSON") is None
    assert parse_llm_response('{"relevance_score": 4}') is None


def test_evaluate_answer_returns_score_and_pass_flag():
    with patch("core.requests.post", return_value=_mock_llm_response(_scores(5, 5, 4))):
        result = evaluate_answer(
            question="信用卡怎么提额？",
            answer="需要良好用卡记录。",
            candidate_docs=[{"content": "提额需要良好记录"}],
            llm_service=_llm_service(),
        )
    assert result["overall_score"] == pytest.approx(4.7)
    assert result["is_passed"] is True


def test_evaluate_answer_returns_default_on_llm_failure():
    mock_resp = MagicMock()
    mock_resp.status_code = 500
    mock_resp.text = "Internal Server Error"
    with patch("core.requests.post", return_value=mock_resp):
        result = evaluate_answer(
            question="测试问题",
            answer="测试答案",
            candidate_docs=[],
            llm_service=_llm_service(),
        )
    assert result["overall_score"] == 0.0
    assert result["is_passed"] is False
    assert result["relevance_score"] == 0


def test_parse_candidate_docs_accepts_json_string():
    result = _parse_candidate_docs(json.dumps([{"content": "测试", "custom_key": 123}]))
    assert result == [{"content": "测试", "custom_key": 123}]


def test_parse_candidate_docs_invalid_values_become_empty_list():
    for value in ("", "not json", '{"key": "value"}', None, 42):
        assert _parse_candidate_docs(value) == []


def test_validate_rejects_required_field_errors():
    valid_input = {"question": "问题", "answer": "答案", "llm_service": _llm_service()}
    cases = [
        {**valid_input, "question": "  "},
        {k: v for k, v in valid_input.items() if k != "answer"},
        {k: v for k, v in valid_input.items() if k != "llm_service"},
        {**valid_input, "llm_service": {"base_url": "http://f", "api_key": "k"}},
    ]
    for case in cases:
        ok, msg = _validate(case)
        assert ok is False
        assert msg


def test_validate_score_threshold_range():
    base_input = {"question": "问题", "answer": "答案", "llm_service": _llm_service()}
    for threshold in (None, "", 1.0, 3.0, 5.0, "4.5"):
        ok, msg = _validate({**base_input, "score_threshold": threshold})
        assert ok is True
        assert msg == ""
    for threshold in ("bad", 0.9, 5.1, float("nan"), True):
        ok, msg = _validate({**base_input, "score_threshold": threshold})
        assert ok is False
        assert "score_threshold" in msg


def test_run_success_with_json_candidate_docs():
    docs_json = json.dumps([{"content": "提额需要良好记录"}])
    with patch("core.requests.post", return_value=_mock_llm_response(_scores(4, 5, 4))):
        result = run(
            {
                "question": "信用卡怎么提额？",
                "answer": "需要良好用卡记录。",
                "candidate_docs": docs_json,
                "llm_service": _llm_service(),
            }
        )
    assert result["code"] == 200
    assert result["data"]["overall_score"] == pytest.approx(4.3, abs=0.1)
    assert result["data"]["is_passed"] is True


def test_run_empty_docs_returns_success_with_note():
    with patch("core.requests.post", return_value=_mock_llm_response(_scores(4, 0, 3))):
        result = run(
            {
                "question": "什么是AUM？",
                "answer": "AUM是资产管理规模。",
                "llm_service": _llm_service(),
            }
        )
    assert result["code"] == 200
    assert result["data"]["factual_consistency_score"] == 0
    assert "无参考文档" in result["msg"]


def test_run_invalid_score_threshold_returns_param_fail_without_llm_call():
    with patch("core.requests.post") as mock_post:
        result = run(
            {
                "question": "测试",
                "answer": "测试",
                "score_threshold": 9,
                "llm_service": _llm_service(),
            }
        )
    assert result["code"] == 400
    assert result["data"] == {}
    mock_post.assert_not_called()


def test_run_custom_doc_chunk_field_is_sent_to_llm():
    docs_json = json.dumps([{"chunk": "这是chunk字段的内容"}])
    with patch("core.requests.post", return_value=_mock_llm_response(_scores())) as mock_post:
        result = run(
            {
                "question": "测试问题",
                "answer": "测试答案",
                "candidate_docs": docs_json,
                "doc_chunk_field": "chunk",
                "llm_service": _llm_service(),
            }
        )
    payload = mock_post.call_args.kwargs["json"]
    assert result["code"] == 200
    assert "这是chunk字段的内容" in payload["messages"][1]["content"]


def test_run_llm_failure_returns_business_fail():
    mock_resp = MagicMock()
    mock_resp.status_code = 500
    mock_resp.text = "Internal Server Error"
    with patch("core.requests.post", return_value=mock_resp):
        result = run({"question": "测试", "answer": "测试", "llm_service": _llm_service()})
    assert result["code"] == 500
    assert result["data"]["overall_score"] == 0.0
