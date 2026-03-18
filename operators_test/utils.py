from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path
from typing import Any

import yaml


def load_operator_main(operator_dir: Path):
    """Load an operator main module with its local imports isolated."""
    operator_dir = Path(operator_dir)
    module_names = [path.stem for path in operator_dir.glob("*.py")]

    sys.path.insert(0, str(operator_dir))
    try:
        for name in module_names:
            sys.modules.pop(name, None)

        spec = importlib.util.spec_from_file_location(f"{operator_dir.name}_main_for_test", operator_dir / "main.py")
        module = importlib.util.module_from_spec(spec)
        assert spec is not None and spec.loader is not None
        spec.loader.exec_module(module)
        return module
    finally:
        sys.path.pop(0)


def load_cases(cases_path: Path) -> list[dict[str, Any]]:
    with Path(cases_path).open("r", encoding="utf-8") as fh:
        return json.load(fh)


def load_operator_yml(operator_dir: Path) -> dict[str, Any]:
    with (Path(operator_dir) / "operator.yml").open("r", encoding="utf-8") as fh:
        return yaml.safe_load(fh)


def assert_response_shape(result: dict[str, Any]) -> None:
    assert isinstance(result, dict)
    assert "code" in result
    assert "msg" in result
    assert "data" in result


def output_param_ids(operator_dir: Path) -> list[str]:
    operator_yml = load_operator_yml(operator_dir)
    return [item["param_id"] for item in operator_yml["output_params"]]
