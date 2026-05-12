"""file_reconstructor_1_0_0 case tests.

Run: uv run pytest -s operators_test/file_reconstructor_1_0_0/test_cases.py -v
"""

from __future__ import annotations

import copy
from pathlib import Path

import pytest

from operators_test.utils import (
    assert_response_shape,
    load_cases,
    load_operator_main,
    operator_dir,
    print_case_result,
)
from operators_test.file_reconstructor_1_0_0.test_operator import _install_mock_runtime


ROOT_DIR = Path(__file__).resolve().parents[2]
OPERATOR_DIR = operator_dir("file_reconstructor_1_0_0", ROOT_DIR)
CASES = load_cases(Path(__file__).with_name("cases.json"))


def _case_param(case: dict):
    if case.get("slow"):
        return pytest.param(case, marks=pytest.mark.slow, id=case["name"])
    return pytest.param(case, id=case["name"])


def _batch_objects(case_name: str):
    if case_name != "batch_mixed_quality":
        return None
    return [
        {"key": "raw/pass_doc.txt"},
        {"key": "raw/manual_doc.txt"},
        {"key": "raw/quality_fail_doc.txt"},
        {"key": "raw/eval_failed_doc.txt"},
    ]


@pytest.mark.parametrize("case", [_case_param(c) for c in CASES])
def test_run_case(case: dict, monkeypatch, tmp_path):
    """执行单条人工验收用例，并统一打印输入输出。"""
    main = load_operator_main(OPERATOR_DIR)
    _install_mock_runtime(monkeypatch, tmp_path, objects=_batch_objects(case["name"]))

    input_data = copy.deepcopy(case["input"])
    input_data.setdefault("obs_config", {})
    input_data["obs_config"]["temp_root"] = str(tmp_path / case["name"] / "temp")

    result = main.run(input_data)

    print_case_result("file_reconstructor_1_0_0", case, result)
    assert_response_shape(result)
    assert isinstance(result["data"], dict)
    if case.get("type") == "negative":
        assert result["code"] == 400
    else:
        assert result["code"] == 200
