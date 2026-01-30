# -*- coding: utf-8 -*-

from __future__ import annotations

import shutil
import tempfile
from pathlib import Path

from scheduler.build_whl.wheel_builder.config import BuildConfig
from scheduler.build_whl.wheel_builder.templates import load_templates
from scheduler.build_whl.wheel_builder.utils import ensure_build_tools, has_uv, has_pip
from scheduler.build_whl.wheel_builder.validator import validate_inputs
from scheduler.build_whl.wheel_builder.builders.dependencies_wheel import build_dependencies_wheel
from scheduler.build_whl.wheel_builder.builders.operators_wheel import build_operators_wheel
from scheduler.build_whl.wheel_builder.builders.scheduler_wheel import build_scheduler_wheel


def default_config(script_file: str) -> BuildConfig:
    """
    创建构建配置

    Args:
        script_file: 脚本文件路径，用于确定根目录
    """
    script_dir = Path(script_file).resolve().parent
    root = Path(script_file).resolve().parents[1]
    template_dir = root / "scheduler" / "build_whl" / "build_templates"

    version = "1.0.0"
    use_uv = None
    dist_dir_name = "dist_wheels"
    tmp_root_name = ".build_tmp"

    tmp_root = root / tmp_root_name
    dist_dir = root / dist_dir_name

    return BuildConfig(
        root=root,
        root_pyproject=root / "pyproject.toml",
        operators_dir=root / "operators",
        scheduler_dir=root / "scheduler",
        dist_dir=dist_dir,
        tmp_root=tmp_root,
        version=version,
        script_dir=script_dir,
        template_dir=template_dir,
        site_customize_tpl=template_dir / "znwd_operators/vendor_sitecustomize.py",
        vendor_init_tpl=template_dir / "znwd_operators/vendor_init.py",
        operators_init_tpl=template_dir / "znwd_operators/znwd_operators_init.py",
        znwd_operators_toml=template_dir / "znwd_operators/znwd_operators.toml",
        znwd_dependencies_toml=template_dir / "znwd_dependencies/znwd_dependencies.toml",
        znwd_scheduler_toml=template_dir / "znwd_scheduler/znwd_scheduler.toml",
        use_uv=use_uv,
    )


if __name__ == "__main__":

    cfg = default_config(
        script_file=__file__
    )

    templates = load_templates(cfg)

    print(f"[INFO] ROOT = {cfg.root}")
    print(f"[INFO] VERSION = {cfg.version}")

    # 显示构建模式
    if cfg.use_uv is True:
        print(f"[INFO] 模式 = 强制使用 uv")
    elif cfg.use_uv is False:
        print(f"[INFO] 模式 = 强制使用 pip")
    else:
        print(f"[INFO] 模式 = 自动选择 (uv优先)")

    # 检查可用的包管理工具
    if has_uv():
        print("[INFO] ✓ 检测到 uv")
    elif has_pip():
        print("[INFO] ✓ 检测到 pip")
    else:
        print("[WARN] x 未检测到 uv 或 pip，请确保依赖已手动安装")

    validate_inputs(cfg)
    ensure_build_tools(use_uv=cfg.use_uv)

    cfg.tmp_root.mkdir(parents=True, exist_ok=True)
    cfg.dist_dir.mkdir(parents=True, exist_ok=True)

    td = tempfile.mkdtemp(prefix="wheel_build_", dir=str(cfg.tmp_root))
    tmp = Path(td)

    try:
        build_dependencies_wheel(cfg, tmp, templates["znwd_dependencies"])
        build_operators_wheel(cfg, tmp, templates["znwd_operators"])
        build_scheduler_wheel(cfg, tmp, templates["znwd_scheduler"])
    finally:
        shutil.rmtree(td, ignore_errors=True)

    print("\n[OK] wheel 构建完成：")
    for w in sorted(cfg.dist_dir.glob("*.whl")):
        print("  -", w.name)