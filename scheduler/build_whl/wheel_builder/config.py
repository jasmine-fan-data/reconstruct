# -*- coding: utf-8 -*-

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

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
        znwd_dependencies_toml = template_dir / "znwd_dependencies/znwd_dependencies.toml",
        znwd_scheduler_toml = template_dir / "znwd_scheduler/znwd_scheduler.toml",
        use_uv=use_uv,
    )