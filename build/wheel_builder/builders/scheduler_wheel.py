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

    # 只复制 scheduler 包
    dst_scheduler = proj / "scheduler"
    copytree_filtered(cfg.scheduler_dir, dst_scheduler)
    ensure_init_pkg(dst_scheduler)

    # 生成 pyproject.toml
    write_pyproject(cfg, proj, template)

    # 构建 wheel
    build_wheel(cfg.dist_dir, proj)
