# -*- coding: utf-8 -*-

from __future__ import annotations

from pathlib import Path

from ..build_backend import build_wheel, install_to_target
from ..deps_reader import read_root_dependencies
from ..pyproject_writer import write_pyproject
from ..templates import WheelTemplate
from ..utils import copy_py_template


def build_dependencies_wheel(cfg, tmp: Path, template: WheelTemplate) -> str:
    """构建 dependencies wheel，返回wheel文件路径"""
    deps = read_root_dependencies(cfg)

    proj = tmp / "znwd_dependencies"
    pkg = proj / "znwd_dependencies"
    vendor_root = pkg / "vendor" / "site-packages"
    vendor_root.mkdir(parents=True, exist_ok=True)

    install_to_target(vendor_root, deps, use_uv=cfg.use_uv)

    copy_py_template(pkg / "sitecustomize.py", cfg.site_customize_tpl)
    copy_py_template(pkg / "__init__.py", cfg.vendor_init_tpl)

    write_pyproject(cfg, proj, template)
    build_wheel(cfg.dist_dir, proj)

    # 返回构建的wheel文件名
    wheel_files = list(cfg.dist_dir.glob("znwd_dependencies*.whl"))
    if wheel_files:
        return str(wheel_files[0])
    return ""