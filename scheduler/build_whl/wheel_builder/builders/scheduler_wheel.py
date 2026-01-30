# -*- coding: utf-8 -*-

from __future__ import annotations

from pathlib import Path
from loguru import logger

from ..build_backend import build_wheel
from ..pyproject_writer import write_pyproject
from ..templates import WheelTemplate
from ..utils import copytree_filtered, ensure_init_pkg, require_file
from ..config import get_pack_config_overrides


def apply_pack_config_overrides_to_file(config_file: Path) -> bool:
    """
    应用打包配置覆盖到指定的配置文件

    Args:
        config_file: 配置文件的路径

    Returns:
        bool: 是否成功应用配置
    """
    try:
        import yaml

        if not config_file.exists():
            logger.warning(f"配置文件不存在: {config_file}")
            return False

        # 读取配置文件
        with open(config_file, 'r', encoding='utf-8') as f:
            config_data = yaml.safe_load(f)

        logger.info(f"应用打包配置覆盖到: {config_file}")

        # 获取配置覆盖
        overrides = get_pack_config_overrides()

        # 应用每个覆盖
        for config_path, new_value in overrides.items():
            keys = config_path.split('.')

            current = config_data
            for i, key in enumerate(keys[:-1]):
                if key not in current:
                    current[key] = {}
                current = current[key]

            original_value = current.get(keys[-1], "未设置")
            current[keys[-1]] = new_value

            logger.info(f"  - {config_path}: {original_value} -> {new_value}")

        # 写回配置文件
        with open(config_file, 'w', encoding='utf-8') as f:
            yaml.dump(config_data, f, default_flow_style=False,
                      sort_keys=False, allow_unicode=True, indent=2)

        logger.info("打包配置覆盖应用完成")
        return True

    except Exception as e:
        logger.error(f"应用打包配置覆盖失败: {e}")
        import traceback
        logger.error(f"详细堆栈: {traceback.format_exc()}")
        return False


def build_scheduler_wheel(cfg, tmp: Path, template: WheelTemplate) -> None:
    require_file(cfg.scheduler_dir, "scheduler 目录")

    proj = tmp / "znwd_scheduler"
    pkg = proj / "znwd_scheduler"

    logger.info("构建 scheduler wheel...")
    logger.info(f"源目录: {cfg.scheduler_dir}")
    logger.info(f"目标目录: {pkg}")

    # 复制 scheduler 目录内容到 znwd_scheduler 包中
    copytree_filtered(cfg.scheduler_dir, pkg)
    ensure_init_pkg(pkg)

    # ============ 应用打包配置覆盖 ============
    config_file = pkg / "config" / "config.yaml"
    if config_file.exists():
        logger.info("正在处理 scheduler 包的配置文件...")
        apply_pack_config_overrides_to_file(config_file)
    else:
        logger.warning(f"未找到配置文件: {config_file}")

    # 生成 pyproject.toml
    write_pyproject(cfg, proj, template)

    # 构建 wheel
    build_wheel(cfg.dist_dir, proj)