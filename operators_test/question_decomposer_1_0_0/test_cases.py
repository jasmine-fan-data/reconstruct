"""question_decomposer_1_0_0 用例测试（调用 run() 并打印输入输出，供人工验收）。

Run: uv run pytest -s operators_test/question_decomposer_1_0_0/test_cases.py -v
"""

from __future__ import annotations

from pathlib import Path
from unittest.mock import patch

import pytest

from operators_test.utils import assert_response_shape, load_cases, load_operator_main, operator_dir, print_case_result

ROOT_DIR = Path(__file__).resolve().parents[2]
OPERATOR_DIR = operator_dir("question_decomposer_1_0_0", ROOT_DIR)
CASES = load_cases(Path(__file__).with_name("cases.json"))


def _fake_model_output(case_name: str) -> dict:
    mapping = {
        "single_question_no_decompose": {
            "need_decompose": False,
            "sub_questions": [
                {"id": "q1", "question": "信用卡可以提现吗？", "question_type": "open_domain"},
            ],
        },
        "dual_intent_decompose": {
            "need_decompose": True,
            "sub_questions": [
                {"id": "q1", "question": "白金信用卡年费如何减免？", "question_type": "knowledge_base"},
                {"id": "q2", "question": "白金信用卡和普通信用卡有哪些区别？", "question_type": "open_domain"},
            ],
        },
        "multi_object_decompose": {
            "need_decompose": True,
            "sub_questions": [
                {"id": "q1", "question": "招商银行信用卡年费是多少？", "question_type": "knowledge_base"},
                {"id": "q2", "question": "中国工商银行信用卡年费是多少？", "question_type": "knowledge_base"},
            ],
        },
        "comparison_judgement_no_decompose": {
            "need_decompose": False,
            "sub_questions": [
                {"id": "q1", "question": "白金卡和普卡哪个更适合我？", "question_type": "open_domain"},
            ],
        },
    }
    return mapping[case_name]


@pytest.mark.parametrize("case", [pytest.param(case, id=case["name"]) for case in CASES])
def test_run_case(case: dict):
    main = load_operator_main(OPERATOR_DIR)

    if case["name"] == "invalid_allowed_types":
        result = main.run(case["input"])
    else:
        with patch.object(main, "decompose_question", return_value=_fake_model_output(case["name"])):
            result = main.run(case["input"])

    print_case_result("question_decomposer_1_0_0", case, result)
    assert_response_shape(result)
    assert isinstance(result["data"], dict)
