"""generic_knowledge_retriever_1_0_0 用例测试（调用 run() 并打印输入输出，供人工验收）。

Run: uv run pytest -s operators_test/generic_knowledge_retriever_1_0_0/test_cases.py -v
Skip slow: uv run pytest -s operators_test/generic_knowledge_retriever_1_0_0/test_cases.py -v -m "not slow"
"""

from __future__ import annotations

from pathlib import Path

import pytest

from operators_test.utils import (
    assert_response_shape,
    load_cases,
    load_operator_main,
    operator_dir,
    print_case_result,
)

ROOT_DIR = Path(__file__).resolve().parents[2]
OPERATOR_DIR = operator_dir("generic_knowledge_retriever_1_0_0", ROOT_DIR)
CASES = load_cases(Path(__file__).with_name("cases.json"))


def _case_param(case: dict):
    """按 cases.json 的 slow 标记决定是否归入慢用例。"""
    if case.get("slow"):
        return pytest.param(case, marks=pytest.mark.slow, id=case["name"])
    return pytest.param(case, id=case["name"])


@pytest.mark.parametrize("case", [_case_param(c) for c in CASES])
def test_run_case(case: dict):
    """执行单条人工验收用例，并统一打印输入输出。"""
    main = load_operator_main(OPERATOR_DIR)

    result = main.run(case["input"])

    print_case_result("generic_knowledge_retriever_1_0_0", case, result)
    assert_response_shape(result)
    assert isinstance(result["data"], dict)
