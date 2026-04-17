"""data_merger business cases -- run cases and print output for manual review.

Run: uv run pytest -s operators_test/data_merger_1_0_0/test_cases.py
"""

from __future__ import annotations

import json
from pathlib import Path

from operators_test.utils import assert_response_shape, load_cases, load_operator_main, operator_dir


ROOT_DIR = Path(__file__).resolve().parents[2]
OPERATOR_DIR = operator_dir("data_merger_1_0_0", ROOT_DIR)
CASES = load_cases(Path(__file__).with_name("cases.json"))


def test_run_cases():
    main = load_operator_main(OPERATOR_DIR)
    for case in CASES:
        result = main.run(case["input"])

        print(f"\n[data_merger] {case['name']}: {case.get('desc', '')}")
        print(json.dumps(case["input"], ensure_ascii=False, indent=2))
        print(json.dumps(result, ensure_ascii=False, indent=2))

        assert_response_shape(result)
        assert "candidate_docs" in result["data"]
        assert isinstance(result["data"]["candidate_docs"], list)
