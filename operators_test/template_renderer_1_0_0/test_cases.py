"""template_renderer_1_0_0 用例测试（调用 run() 并打印输入输出，供人工验收）。

Run: uv run pytest -s operators_test/template_renderer_1_0_0/test_cases.py -v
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
OPERATOR_DIR = operator_dir("template_renderer_1_0_0", ROOT_DIR)
CASES = load_cases(Path(__file__).with_name("cases.json"))


@pytest.mark.parametrize("case", [pytest.param(c, id=c["name"]) for c in CASES])
def test_run_case(case: dict):
    """执行单条人工验收用例，并统一打印输入输出。"""
    main = load_operator_main(OPERATOR_DIR)

    result = main.run(case["input"])

    print_case_result("template_renderer_1_0_0", case, result)
    assert_response_shape(result)
    assert isinstance(result["data"], dict)
