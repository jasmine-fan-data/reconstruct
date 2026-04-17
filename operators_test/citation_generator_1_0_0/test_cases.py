"""citation_generator business cases -- run cases and print output for manual review.

Run: uv run pytest -s operators_test/citation_generator_1_0_0/test_cases.py
"""

from __future__ import annotations

import json
from pathlib import Path

from operators_test.utils import assert_response_shape, load_cases, load_operator_main, operator_dir


ROOT_DIR = Path(__file__).resolve().parents[2]
OPERATOR_DIR = operator_dir("citation_generator_1_0_0", ROOT_DIR)
CASES = load_cases(Path(__file__).with_name("cases.json"))


def test_run_cases():
    main = load_operator_main(OPERATOR_DIR)
    for case in CASES:
        result = main.run(case["input"])

        print(f"\n[citation_generator] {case['name']}: {case.get('desc', '')}")
        print(json.dumps(case["input"], ensure_ascii=False, indent=2))
        print(json.dumps(result, ensure_ascii=False, indent=2))

        assert_response_shape(result)
        assert "annotated_answer" in result["data"]
        assert "citations" in result["data"]
        assert "references" in result["data"]
        assert isinstance(result["data"]["citations"], list)
        assert isinstance(result["data"]["references"], list)
