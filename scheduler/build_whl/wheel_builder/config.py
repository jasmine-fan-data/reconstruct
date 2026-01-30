# -*- coding: utf-8 -*-

from dataclasses import dataclass
from pathlib import Path
from typing import Dict, Any


@dataclass
class BuildConfig:
    """构建配置"""
    version: str
    operators_dir: Path
    use_uv: bool = None
    dist_dir: Path = None
    tmp_root: Path = None
    script_dir: Path = None
    template_dir: Path = None
    scheduler_dir: Path = None

    def __post_init__(self):

        # 设置默认值
        if self.dist_dir is None:
            self.dist_dir = self.operators_dir.parent / "dist_wheels"

        if self.tmp_root is None:
            self.tmp_root = self.operators_dir.parent / ".build_tmp"

        if self.script_dir is None:
            self.script_dir = Path(__file__).parent

        if self.template_dir is None:
            build_whl_root = self.script_dir.parent
            self.template_dir = build_whl_root / "build_templates"

        if self.scheduler_dir is None:
            self.scheduler_dir = self.operators_dir.parent / "app"

        # 定义模板文件路径
        self.root_pyproject = self.operators_dir.parent / "pyproject.toml"
        self.znwd_dependencies_toml = self.template_dir / "znwd_dependencies" / "znwd_dependencies.toml"
        self.znwd_operators_toml = self.template_dir / "znwd_operators" / "znwd_operators.toml"
        self.znwd_scheduler_toml = self.template_dir / "znwd_scheduler" / "znwd_scheduler.toml"
        self.site_customize_tpl = self.template_dir / "znwd_operators" / "vendor_sitecustomize.py"
        self.vendor_init_tpl = self.template_dir / "znwd_operators" / "vendor_init.py"
        self.operators_init_tpl = self.template_dir / "znwd_operators" / "znwd_operators_init.py"
        self.version_placeholder = "__VERSION__"


def create_api_build_config(
    version: str,
    operators_dir: Path,
    use_uv: bool = None,
    dist_dir: Path = None,
    tmp_root: Path = None
) -> BuildConfig:
    """创建API构建配置"""
    return BuildConfig(
        version=version,
        operators_dir=operators_dir,
        use_uv=use_uv,
        dist_dir=dist_dir,
        tmp_root=tmp_root
    )


def create_local_build_config(
    version: str,
    operators_dir: Path,
    use_uv: bool = None,
    dist_dir: Path = None,
    tmp_root: Path = None
) -> BuildConfig:
    """创建本地构建配置"""
    return BuildConfig(
        version=version,
        operators_dir=operators_dir,
        use_uv=use_uv,
        dist_dir=dist_dir,
        tmp_root=tmp_root
    )


def get_pack_config_overrides() -> Dict[str, Any]:
    """
    获取打包配置覆盖
    在构建过程中，某些配置需要被替换为特定值
    """
    return {
        'logs.generate_logs': True,
        'logs.enable_server_logging': False,
        'redis_logs.enable_stdout_logs': False
    }