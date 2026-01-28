# -*- coding: utf-8 -*-

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Dict, Any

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


def get_pack_config_overrides() -> Dict[str, Any]:
    """
    返回打包时需要替换的配置项

    注意：这些配置只会影响打包后的Wheel包，不会修改原始文件
    """
    return {
        'cache.operators_dir': '../znwd_operators/operators',
        'cache.enable_obs_download': False,
        'redis_logs.enable_stdout_logs': False,
    }


def apply_pack_config_overrides(config_file: Path) -> bool:
    """
    应用打包配置覆盖到指定的配置文件

    Args:
        config_file: 配置文件的路径

    Returns:
        bool: 是否成功应用配置
    """
    try:
        import yaml

        # 读取配置文件
        with open(config_file, 'r', encoding='utf-8') as f:
            config_data = yaml.safe_load(f)

        print(f"[INFO] 应用打包配置覆盖到: {config_file}")

        # 获取配置覆盖
        overrides = get_pack_config_overrides()

        # 应用每个覆盖
        for config_path, new_value in overrides.items():
            keys = config_path.split('.')

            # 导航到配置的对应部分
            current = config_data
            for i, key in enumerate(keys[:-1]):
                if key not in current:
                    current[key] = {}
                current = current[key]

            # 设置值
            original_value = current.get(keys[-1], "未设置")
            current[keys[-1]] = new_value

            print(f"  - {config_path}: {original_value} -> {new_value}")

        # 写回配置文件
        with open(config_file, 'w', encoding='utf-8') as f:
            yaml.dump(config_data, f, default_flow_style=False,
                      sort_keys=False, allow_unicode=True, indent=2)

        print(f"[INFO] 打包配置覆盖应用完成")
        return True

    except Exception as e:
        print(f"[ERROR] 应用打包配置覆盖失败: {e}")
        import traceback
        traceback.print_exc()
        return False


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