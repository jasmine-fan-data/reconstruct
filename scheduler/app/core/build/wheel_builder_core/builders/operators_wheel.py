# -*- coding: utf-8 -*-

from __future__ import annotations

from pathlib import Path
from typing import Set

from ..build_backend import build_wheel
from ..operators import iter_operator_dirs
from ..pyproject_writer import write_pyproject
from ..templates import WheelTemplate
from ..utils import copy_py_template, copytree_filtered, ensure_init_pkg


def _add_import_to_py_files(py_file: Path, import_statement: str = "import znwd_dependencies") -> None:
    """给 Python 文件开头添加 import 语句"""
    if not py_file.exists():
        return

    content = py_file.read_text(encoding="utf-8")

    # 检查是否已经包含这个导入
    if import_statement in content:
        return

    lines = content.splitlines(keepends=True)
    new_lines = []

    # 处理编码声明
    if lines and lines[0].startswith("#!"):
        new_lines.append(lines[0])
        new_lines.append(f"{import_statement}\n")
        if len(lines) > 1:
            new_lines.extend(lines[1:])
    elif lines and lines[0].startswith("# -*- coding:"):
        new_lines.append(lines[0])
        new_lines.append(f"{import_statement}\n")
        if len(lines) > 1:
            new_lines.extend(lines[1:])
    else:
        new_lines.append(f"{import_statement}\n")
        new_lines.extend(lines)

    py_file.write_text("".join(new_lines), encoding="utf-8")


def _process_operator_py_files(operator_dir: Path) -> None:
    """递归处理算子目录中的所有 Python 文件，添加 import"""
    if not operator_dir.exists():
        return

    # 收集所有 Python 文件
    py_files: Set[Path] = set()
    for pattern in ("*.py", "**/*.py"):
        py_files.update(operator_dir.glob(pattern))

    # 处理每个 Python 文件
    for py_file in py_files:
        if "__pycache__" in str(py_file):
            continue
        _add_import_to_py_files(py_file)


def build_operators_wheel(cfg, tmp: Path, template: WheelTemplate) -> str:
    """构建 operators wheel，返回wheel文件路径"""
    proj = tmp / "znwd_operators"
    pkg = proj / "znwd_operators"

    ops_root = pkg / "operators"
    ops_root.mkdir(parents=True, exist_ok=True)
    ensure_init_pkg(ops_root)

    count = 0
    for op_dir in iter_operator_dirs(cfg.operators_dir):
        dst = ops_root / op_dir.name
        copytree_filtered(op_dir, dst)
        ensure_init_pkg(dst)

        # 处理算子目录中的所有 Python 文件，添加 import znwd_dependencies
        _process_operator_py_files(dst)

        count += 1

    if count == 0:
        raise RuntimeError("未找到任何算子（缺少 operator.yml）")

    copy_py_template(pkg / "__init__.py", cfg.operators_init_tpl)

    write_pyproject(cfg, proj, template)
    build_wheel(cfg.dist_dir, proj)

    # 返回构建的wheel文件名
    wheel_files = list(cfg.dist_dir.glob("znwd_operators*.whl"))
    if wheel_files:
        return str(wheel_files[0])
    return ""