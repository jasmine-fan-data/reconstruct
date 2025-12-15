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

    dst_scheduler = proj / "scheduler"
    copytree_filtered(cfg.scheduler_dir, dst_scheduler)
    ensure_init_pkg(dst_scheduler)

    src_app = cfg.scheduler_dir / "app"
    if not src_app.exists():
        raise RuntimeError(f"未找到 scheduler/app 目录: {src_app}")

    dst_app = proj / "app"
    copytree_filtered(src_app, dst_app)
    ensure_init_pkg(dst_app)

    ensure_init_pkg(dst_scheduler / "app")

    write_pyproject(cfg, proj, template)
    build_wheel(cfg.dist_dir, proj)
