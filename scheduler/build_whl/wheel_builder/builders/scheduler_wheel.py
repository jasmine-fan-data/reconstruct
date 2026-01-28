# -*- coding: utf-8 -*-

from __future__ import annotations

from pathlib import Path

from ..build_backend import build_wheel
from ..pyproject_writer import write_pyproject
from ..templates import WheelTemplate
from ..utils import copytree_filtered, ensure_init_pkg, require_file


def build_scheduler_wheel(cfg, tmp: Path, template: WheelTemplate) -> None:
    require_file(cfg.scheduler_dir, "scheduler 目录")

    proj = tmp / "znwd_scheduler"
    pkg = proj / "znwd_scheduler"

    # 复制 scheduler 目录内容到 znwd_scheduler 包中
    copytree_filtered(cfg.scheduler_dir, pkg)
    ensure_init_pkg(pkg)

    # 生成 pyproject.toml
    write_pyproject(cfg, proj, template)

    # 构建 wheel
    build_wheel(cfg.dist_dir, proj)