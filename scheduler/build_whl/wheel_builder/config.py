# -*- coding: utf-8 -*-

from __future__ import annotations

from dataclasses import dataclass, replace as dataclass_replace
from pathlib import Path
from typing import Dict, Any
import sys
import os

_VERSION_PLACEHOLDER = "__VERSION__"


@dataclass(frozen=True)
class BuildConfig:
    root: Path
    root_pyproject: Path
    operators_dir: Path
    scheduler_dir: Path

    dist_dir: Path
    tmp_root: Path

    version: str

    script_dir: Path
    template_dir: Path

    site_customize_tpl: Path
    vendor_init_tpl: Path
    operators_init_tpl: Path

    znwd_dependencies_toml: Path
    znwd_operators_toml: Path
    znwd_scheduler_toml: Path

    use_uv: bool | None = None

    @property
    def version_placeholder(self) -> str:
        return _VERSION_PLACEHOLDER

    def replace(self, **changes) -> BuildConfig:
        """创建配置副本并更新字段"""
        return dataclass_replace(self, **changes)


def detect_build_root() -> Path:
    """
    自动检测构建模块根目录
    """
    current_file = Path(__file__).resolve()

    if current_file.name == "config.py" and current_file.parent.name == "wheel_builder":
        build_whl_root = current_file.parent.parent
        if build_whl_root.name == "build_whl":
            return build_whl_root.parent

    possible_paths = [
        Path.cwd(),
        current_file.parent.parent.parent,
        Path(os.getenv("ZNWD_PROJECT_ROOT", "")),
    ]

    for path in possible_paths:
        if path and path.exists():
            build_whl_path = path / "build_whl"
            if build_whl_path.exists():
                return path

    for path_str in sys.path:
        path = Path(path_str)
        if path.exists():
            build_whl_path = path / "build_whl"
            if build_whl_path.exists():
                return path

    raise RuntimeError("无法检测到构建模块根目录，请设置 ZNWD_PROJECT_ROOT 环境变量")


def create_build_config(
        version: str = "1.0.0",
        use_uv: bool | None = None,
        dist_dir_name: str = "dist_wheels",
        tmp_root_name: str = ".build_tmp",
        operators_dir_name: str = "operators",
        scheduler_dir_name: str = "scheduler"
) -> BuildConfig:
    """
    创建构建配置

    Args:
        version: 版本号
        use_uv: 是否使用uv
        dist_dir_name: 输出目录名
        tmp_root_name: 临时目录名
        operators_dir_name: 算子目录名
        scheduler_dir_name: scheduler目录名
    """
    # 检测根目录
    root = detect_build_root()

    # 构建目录路径
    tmp_root = root / tmp_root_name
    dist_dir = root / dist_dir_name

    # 模板目录
    build_whl_path = root / "build_whl"
    template_dir = build_whl_path / "build_templates"

    return BuildConfig(
        root=root,
        root_pyproject=root / "pyproject.toml",
        operators_dir=root / operators_dir_name,
        scheduler_dir=root / scheduler_dir_name,
        dist_dir=dist_dir,
        tmp_root=tmp_root,
        version=version,
        script_dir=build_whl_path / "wheel_builder",
        template_dir=template_dir,
        site_customize_tpl=template_dir / "znwd_operators/vendor_sitecustomize.py",
        vendor_init_tpl=template_dir / "znwd_operators/vendor_init.py",
        operators_init_tpl=template_dir / "znwd_operators/znwd_operators_init.py",
        znwd_operators_toml=template_dir / "znwd_operators/znwd_operators.toml",
        znwd_dependencies_toml=template_dir / "znwd_dependencies/znwd_dependencies.toml",
        znwd_scheduler_toml=template_dir / "znwd_scheduler/znwd_scheduler.toml",
        use_uv=use_uv,
    )


def get_pack_config_overrides() -> Dict[str, Any]:
    """
    返回打包时需要替换的配置项
    """
    return {
        'cache.operators_dir': '../znwd_operators/operators',
        'cache.enable_obs_download': False,
        'redis_logs.enable_stdout_logs': False,
    }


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