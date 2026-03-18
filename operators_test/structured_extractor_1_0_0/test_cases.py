"""structured_extractor business cases -- run cases and print output for manual review.

Real LLM calls for demo_success; run slow tests with: uv run pytest -s operators_test/structured_extractor_1_0_0/test_cases.py
Skip slow: uv run pytest -s operators_test/structured_extractor_1_0_0/test_cases.py -m "not slow"
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from operators_test.utils import assert_response_shape, load_cases, load_operator_main, operator_dir


ROOT_DIR = Path(__file__).resolve().parents[2]
OPERATOR_DIR = operator_dir("structured_extractor_1_0_0", ROOT_DIR)
CASES = load_cases(Path(__file__).with_name("cases.json"))


@pytest.mark.slow
@pytest.mark.parametrize("case", CASES, ids=[c["name"] for c in CASES])
def test_run_case(case):
    main = load_operator_main(OPERATOR_DIR)
    result = main.run(case["input"])

    print(f"\n[structured_extractor] {case['name']}: {case.get('desc', '')}")
    print(json.dumps(case["input"], ensure_ascii=False, indent=2))
    print(json.dumps(result, ensure_ascii=False, indent=2))

    assert_response_shape(result)
    if result["code"] == 200:
        assert "extracted_fields" in result["data"]
        assert "extracted_json" in result["data"]
