"""generic_filter business cases.

Run: ./.venv/bin/pytest -s operators_test/generic_filter_1_0_0/test_cases.py
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from operators_test.utils import assert_response_shape, load_cases, load_operator_main, operator_dir


ROOT_DIR = Path(__file__).resolve().parents[2]
OPERATOR_DIR = operator_dir("generic_filter_1_0_0", ROOT_DIR)
CASES = load_cases(Path(__file__).with_name("cases.json"))


@pytest.mark.parametrize("case", CASES, ids=[c["name"] for c in CASES])
def test_run_case(case):
    main = load_operator_main(OPERATOR_DIR)
    result = main.run(case["input"])

    print(f"\n[generic_filter] {case['name']}: {case.get('desc', '')}")
    print(json.dumps(case["input"], ensure_ascii=False, indent=2))
    print(json.dumps(result, ensure_ascii=False, indent=2))

    assert_response_shape(result)
    if result["code"] == 200:
        assert "filtered_docs" in result["data"]
        assert "unfiltered_docs" in result["data"]
