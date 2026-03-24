"""entity_normalizer business cases -- run cases and print output for manual review.

Run: uv run pytest -s operators_test/entity_normalizer_1_0_0/test_cases.py
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from operators_test.utils import assert_response_shape, load_cases, load_operator_main, operator_dir


ROOT_DIR = Path(__file__).resolve().parents[2]
OPERATOR_DIR = operator_dir("entity_normalizer_1_0_0", ROOT_DIR)
CASES = load_cases(Path(__file__).with_name("cases.json"))


@pytest.mark.parametrize("case", CASES, ids=[c["name"] for c in CASES])
def test_run_case(case):
    main = load_operator_main(OPERATOR_DIR)
    result = main.run(case["input"])

    print(f"\n[entity_normalizer] {case['name']}: {case.get('desc', '')}")
    print(json.dumps(case["input"], ensure_ascii=False, indent=2))
    print(json.dumps(result, ensure_ascii=False, indent=2))

    assert_response_shape(result)
    assert isinstance(result["data"], dict)
    if result["code"] == 200:
        assert result["data"]["entity_type"] in {"ORG", "INDUSTRY"}
        assert isinstance(result["data"]["normalized"], list)
