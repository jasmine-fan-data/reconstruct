"""data_transformer business cases -- run cases and print output for manual review.

Built-in transforms run locally; llm_transform uses real LLM. Skip slow: -m "not slow"
Run: uv run pytest -s operators_test/data_transformer_1_0_0/test_cases.py
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from operators_test.utils import assert_response_shape, load_cases, load_operator_main, operator_dir


ROOT_DIR = Path(__file__).resolve().parents[2]
OPERATOR_DIR = operator_dir("data_transformer_1_0_0", ROOT_DIR)
CASES = load_cases(Path(__file__).with_name("cases.json"))


def _case_param(case):
    if case.get("name") == "llm_transform":
        return pytest.param(case, marks=pytest.mark.slow, id=case["name"])
    return pytest.param(case, id=case["name"])


@pytest.mark.parametrize("case", [_case_param(c) for c in CASES])
def test_run_case(case):
    main = load_operator_main(OPERATOR_DIR)
    result = main.run(case["input"])

    print(f"\n[data_transformer] {case['name']}: {case.get('desc', '')}")
    print(json.dumps(case["input"], ensure_ascii=False, indent=2))
    print(json.dumps(result, ensure_ascii=False, indent=2))

    assert_response_shape(result)
    if result["code"] == 200:
        assert "output_data" in result["data"]
