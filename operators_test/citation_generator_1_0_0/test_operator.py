"""citation_generator_1_0_0 单元测试。

Run: uv run pytest operators_test/citation_generator_1_0_0/test_operator.py -v
"""

from __future__ import annotations

from operators_test.utils import assert_response_shape, load_operator_main, operator_dir, output_param_ids

from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parents[2]
OPERATOR_DIR = operator_dir("citation_generator_1_0_0", ROOT_DIR)


def _build_valid_inputs() -> dict:
    return {
        "answer": "员工每年享有5天带薪年假。年假不可跨年度累计。",
        "candidate_docs": [
            {
                "content_no": "cn-3-1",
                "content": "员工每年享有5天带薪年假，用于休息和调养。",
                "score": 0.95,
                "metadata": {"doc_id": "doc_001", "name": "员工手册2024.pdf"},
            },
            {
                "content_no": "cn-5-2",
                "content": "年假不可跨年度累计，需在当年内休完。",
                "score": 0.88,
                "metadata": {"doc_id": "doc_002", "name": "考勤管理制度.pdf"},
            },
        ],
        "citation_format": "bracket_number",
    }


def test_required_inputs_validation():
    main = load_operator_main(OPERATOR_DIR)
    result = main.run({})
    assert_response_shape(result)
    assert result["code"] == 400
    assert "answer" in result["msg"]


def test_empty_candidate_docs_fallback():
    main = load_operator_main(OPERATOR_DIR)
    result = main.run({"answer": "这是一句测试答案。", "candidate_docs": []})
    assert_response_shape(result)
    assert result["code"] == 200
    assert result["data"]["annotated_answer"] == "这是一句测试答案。"
    assert result["data"]["citations"] == []
    assert result["data"]["references"] == []


def test_reference_fallback():
    """兼容上游只传 reference 的情况。"""
    main = load_operator_main(OPERATOR_DIR)
    inputs = {
        "answer": "员工每年享有5天带薪年假。",
        "reference": [
            {
                "content_no": "cn-3-1",
                "content": "员工每年享有5天带薪年假，用于休息和调养。",
                "score": 0.95,
                "metadata": {"doc_id": "doc_001", "name": "员工手册2024.pdf"},
            }
        ],
    }
    result = main.run(inputs)
    assert_response_shape(result)
    assert result["code"] == 200
    assert "[1]" in result["data"]["annotated_answer"]
    assert len(result["data"]["references"]) == 1


def test_success_with_bracket_number():
    main = load_operator_main(OPERATOR_DIR)
    result = main.run(_build_valid_inputs())
    assert_response_shape(result)
    assert result["code"] == 200
    annotated = result["data"]["annotated_answer"]
    assert "[1]" in annotated
    assert "[2]" in annotated
    assert len(result["data"]["citations"]) >= 2
    assert len(result["data"]["references"]) == 2


def test_citation_format_bracket_id():
    main = load_operator_main(OPERATOR_DIR)
    inputs = _build_valid_inputs()
    inputs["citation_format"] = "bracket_id"
    result = main.run(inputs)
    assert_response_shape(result)
    assert result["code"] == 200
    annotated = result["data"]["annotated_answer"]
    assert "[doc_001]" in annotated or "[doc_002]" in annotated


def test_citation_format_superscript():
    main = load_operator_main(OPERATOR_DIR)
    inputs = _build_valid_inputs()
    inputs["citation_format"] = "superscript"
    result = main.run(inputs)
    assert_response_shape(result)
    assert result["code"] == 200
    annotated = result["data"]["annotated_answer"]
    # 上标 1 或 2
    assert "¹" in annotated or "²" in annotated


def test_similarity_threshold_filters_low_matches():
    main = load_operator_main(OPERATOR_DIR)
    inputs = {
        "answer": "今天天气不错，适合外出郊游。",
        "candidate_docs": [
            {
                "content_no": "cn-1",
                "content": "员工每年享有5天带薪年假，用于休息和调养。",
                "score": 0.95,
                "metadata": {"doc_id": "doc_001", "name": "员工手册2024.pdf"},
            }
        ],
        "similarity_threshold": 0.99,
    }
    result = main.run(inputs)
    assert_response_shape(result)
    assert result["code"] == 200
    # 答案与文档完全无关且阈值极高，不应产生引用
    assert result["data"]["citations"] == []
    assert "[1]" not in result["data"]["annotated_answer"]


def test_output_params_match_operator_yml():
    expected_ids = set(output_param_ids(OPERATOR_DIR))
    assert {"annotated_answer", "citations", "references"} <= expected_ids
