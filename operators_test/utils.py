from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path
from typing import Any

import yaml


def load_test_config() -> dict[str, Any]:
    """Load `operators_test/config.json` if present.

    Returns:
        dict: Parsed config; empty dict if missing/invalid.
    """

    config_path = Path(__file__).with_name("config.json")
    try:
        if not config_path.exists():
            return {}
        return json.loads(config_path.read_text(encoding="utf-8"))
    except Exception:
        return {}


def configured_operators(enabled_only: bool = True) -> list[dict[str, Any]]:
    """Return operators declared in `operators_test/config.json`.

    Args:
        enabled_only: When True, only return operators with `enabled=true`.
    """

    cfg = load_test_config()
    operators = cfg.get("operators") or []
    if not isinstance(operators, list):
        return []

    result: list[dict[str, Any]] = []
    for item in operators:
        if not isinstance(item, dict):
            continue

        name = str(item.get("name") or "").strip()
        if not name:
            continue

        operator_cfg = {
            "name": name,
            "enabled": bool(item.get("enabled", False)),
        }
        if enabled_only and not operator_cfg["enabled"]:
            continue
        result.append(operator_cfg)

    return result


def enabled_operator_test_dirs(repo_root: Path) -> list[Path]:
    """Return enabled operator test directories under `operators_test/`."""

    return [Path(repo_root) / "operators_test" / op["name"] for op in configured_operators(enabled_only=True)]


def operator_base_dir_name() -> str:
    """Return operator base directory name for tests.

    Defaults to `operators_mock`. Can be overridden via `operators_test/config.json`
    with key `operator_base_dir` (e.g. operators_prod / operators_uat).
    """

    cfg = load_test_config()
    base_dir = str(cfg.get("operator_base_dir") or "operators_mock").strip()
    return base_dir or "operators_mock"


def operator_dir(operator_folder: str, repo_root: Path) -> Path:
    """Build full operator directory path under repo root."""

    return Path(repo_root) / operator_base_dir_name() / operator_folder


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


def print_case_result(operator_name: str, case: dict[str, Any], result: dict[str, Any]) -> None:
    """按统一格式打印用例输入和算子输出，便于人工验收。"""

    print(f"\n[{operator_name}] {case['name']}: {case.get('desc', '')}")
    print("输入：")
    print(json.dumps(case["input"], ensure_ascii=False, indent=2))
    print("输出：")
    print(json.dumps(result, ensure_ascii=False, indent=2))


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
