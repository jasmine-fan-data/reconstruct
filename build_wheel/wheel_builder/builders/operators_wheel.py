# -*- coding: utf-8 -*-

from __future__ import annotations

from pathlib import Path

from ..build_backend import build_wheel
from ..operators import iter_operator_dirs
from ..pyproject_writer import write_pyproject
from ..templates import WheelTemplate
from ..utils import copy_py_template, copytree_filtered, ensure_init_pkg


def build_operators_wheel(cfg, tmp: Path, template: WheelTemplate) -> None:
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
        count += 1

    if count == 0:
        raise RuntimeError("未找到任何算子（缺少 operator.yml）")

    copy_py_template(pkg / "__init__.py", cfg.operators_init_tpl)

    write_pyproject(cfg, proj, template)
    build_wheel(cfg.dist_dir, proj)
