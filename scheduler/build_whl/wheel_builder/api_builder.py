# -*- coding: utf-8 -*-

from typing import Dict, Any

from .config import create_api_build_config
from .templates import load_templates
from .utils import ensure_build_tools
from .builders.operators_wheel import build_operators_wheel as build_wheel_func


def build_operators_wheel(config: Dict[str, Any], build_id: str = None) -> str:
    """API模式构建Wheel包"""
    print(f"[{build_id}] 开始API模式构建...")

    # 创建配置对象
    cfg = create_api_build_config(
        version=config['version'],
        operators_dir=config['operators_dir'],
        use_uv=config.get('use_uv'),
        dist_dir=config.get('dist_dir'),
        tmp_root=config.get('tmp_root')
    )

    # 加载模板
    templates = load_templates(cfg)
    operators_template = templates["znwd_operators"]

    # 确保构建工具
    ensure_build_tools(cfg.use_uv)

    # 创建项目目录
    proj_dir = cfg.tmp_root / "znwd_operators"
    proj_dir.mkdir(parents=True, exist_ok=True)

    # 执行构建
    build_wheel_func(cfg, proj_dir, operators_template)

    # 查找生成的Wheel文件
    wheel_files = list(cfg.dist_dir.glob("*.whl"))
    if not wheel_files:
        raise RuntimeError("未找到生成的Wheel文件")

    wheel_file = wheel_files[0]
    print(f"[{build_id}] 构建完成: {wheel_file}")

    return str(wheel_file)