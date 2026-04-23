"""retrieval_evaluator_1_0_0 单元测试。

Run: uv run pytest operators_test/retrieval_evaluator_1_0_0/test_operator.py -v
"""

import os
import sys

import pytest

sys.path.insert(
    0,
    os.path.join(os.path.dirname(__file__), "..", "..", "operators_mock", "retrieval_evaluator_1_0_0"),
)

from core import _extract_scores, evaluate_retrieval
from main import run


def test_extract_scores_uses_score_field_and_similarity_fallback():
    docs = [
        {"content": "信用卡额度提升申请流程和条件说明", "score": 0.9},
        {"content": "银行存款利率调整通知"},
    ]

    scores = _extract_scores(docs, "score", "content", "信用卡怎么提升额度")

    assert scores[0] == 0.9
    assert 0.0 <= scores[1] <= 1.0


@pytest.mark.parametrize(
    ("docs", "expected_action", "expected_reason"),
    [
        ([], "fallback", "无召回结果"),
        ([{"content": "A", "score": 0.5}], "retry", "召回数量不足"),
    ],
)
def test_evaluate_retrieval_handles_no_docs_and_insufficient_count(docs, expected_action, expected_reason):
    result = evaluate_retrieval(
        question="信用卡怎么提额？",
        candidate_docs=docs,
        min_docs=2,
        doc_score_field="score",
        doc_chunk_field="content",
        min_top_score=0.3,
    )

    assert result["action"] == expected_action
    assert result["is_sufficient"] is False
    assert expected_reason in result["reason"]


def test_evaluate_retrieval_rejects_single_low_score_doc():
    result = evaluate_retrieval(
        question="信用卡怎么提额？",
        candidate_docs=[{"content": "完全无关", "score": 0.0}],
        min_docs=1,
        doc_score_field="score",
        doc_chunk_field="content",
        min_top_score=0.3,
    )

    assert result["action"] == "retry"
    assert result["is_sufficient"] is False
    assert "最高分低于阈值" in result["reason"]


def test_evaluate_retrieval_rejects_low_scores_even_with_clear_gap():
    result = evaluate_retrieval(
        question="信用卡怎么提额？",
        candidate_docs=[
            {"content": "A", "score": 0.10},
            {"content": "B", "score": 0.09},
            {"content": "C", "score": 0.00},
        ],
        min_docs=1,
        doc_score_field="score",
        doc_chunk_field="content",
        min_top_score=0.3,
    )

    assert result["action"] == "retry"
    assert result["is_sufficient"] is False
    assert result["max_score"] == 0.10


def test_evaluate_retrieval_allows_single_high_score_doc():
    result = evaluate_retrieval(
        question="信用卡怎么提额？",
        candidate_docs=[{"content": "提额需要良好记录", "score": 0.85}],
        min_docs=1,
        doc_score_field="score",
        doc_chunk_field="content",
        min_top_score=0.3,
    )

    assert result["action"] == "proceed"
    assert result["is_sufficient"] is True
    assert result["quality_doc_count"] == 1


def test_evaluate_retrieval_retries_when_scores_have_no_quality_layer():
    result = evaluate_retrieval(
        question="测试",
        candidate_docs=[
            {"content": "A", "score": 0.7},
            {"content": "B", "score": 0.7},
            {"content": "C", "score": 0.7},
        ],
        min_docs=1,
        doc_score_field="score",
        doc_chunk_field="content",
        min_top_score=0.3,
    )

    assert result["action"] == "retry"
    assert "分数无差异" in result["reason"]


def test_evaluate_retrieval_proceeds_with_clear_high_quality_head():
    result = evaluate_retrieval(
        question="测试",
        candidate_docs=[
            {"content": "A", "score": 0.95},
            {"content": "B", "score": 0.92},
            {"content": "C", "score": 0.90},
            {"content": "D", "score": 0.50},
            {"content": "E", "score": 0.40},
            {"content": "F", "score": 0.30},
        ],
        min_docs=1,
        doc_score_field="score",
        doc_chunk_field="content",
        min_top_score=0.3,
    )

    assert result["action"] == "proceed"
    assert result["is_sufficient"] is True
    assert result["quality_doc_count"] == 3


@pytest.mark.parametrize(
    "bad_input",
    [
        {"candidate_docs": []},
        {"question": "测试"},
        {"question": "测试", "candidate_docs": ""},
        {"question": "测试", "candidate_docs": "not json"},
        {"question": "测试", "candidate_docs": ["bad"]},
        {"question": "测试", "candidate_docs": [], "min_docs": 101},
        {"question": "测试", "candidate_docs": [], "min_docs": 1.5},
    ],
)
def test_run_rejects_invalid_inputs(bad_input):
    result = run(bad_input)

    assert result["code"] == 400
    assert result["data"] == {}


def test_run_returns_fallback_for_valid_empty_doc_list():
    result = run({"question": "测试", "candidate_docs": []})

    assert result["code"] == 200
    assert result["data"]["action"] == "fallback"


def test_run_uses_custom_fields_and_threshold():
    result = run({
        "question": "信用卡怎么提额？",
        "candidate_docs": [
            {"text": "提额需要良好记录", "relevance": 0.9},
            {"text": "冻结怎么办", "relevance": 0.3},
        ],
        "doc_score_field": "relevance",
        "doc_chunk_field": "text",
        "min_top_score": 0.5,
    })

    assert result["code"] == 200
    assert result["data"]["action"] == "proceed"
    assert result["data"]["quality_doc_count"] == 1
