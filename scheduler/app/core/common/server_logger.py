# -*- coding: utf-8 -*-

"""
日志工具模块
"""

import sys
from pathlib import Path
from loguru import logger
from .config_accessor import ConfigAccessor

# 移除默认处理器
logger.remove()

# 控制台输出
logger.add(
    sys.stdout,
    format="<green>{time:YYYY-MM-DD HH:mm:ss}</green> | <level>{level: <8}</level> | <cyan>{name}</cyan>:<cyan>{function}</cyan>:<cyan>{line}</cyan> - <level>{message}</level>",
    level="INFO"
)


def init_file_logging():
    """
    初始化文件日志，添加文件处理器
    只有在server服务中调用此函数，才会添加文件日志处理器
    """
    # 获取配置
    config_accessor = ConfigAccessor()

    # 检查是否启用文件日志
    enable_file_logging = config_accessor.get('logs', {}).get('enable_server_logging', True)
    if not enable_file_logging:
        logger.info("文件日志功能已禁用")
        return

    # 获取日志目录配置
    log_dir_config = config_accessor.get('logs', {}).get('server_log_dir', './server_logs')

    # 创建日志目录
    log_path = Path(log_dir_config)
    log_path.mkdir(exist_ok=True)

    logger.info(f"初始化文件日志，日志目录: {log_path}")

    # 常规日志文件
    logger.add(
        str(log_path / "engine_{time:YYYY-MM-DD}.log"),
        rotation="00:00",
        retention="30 days",
        compression="zip",
        format="{time:YYYY-MM-DD HH:mm:ss} | {level: <8} | {name}:{function}:{line} - {message}",
        level="DEBUG",
        encoding="utf-8"
    )

    # 错误日志单独记录
    logger.add(
        str(log_path / "engine_error_{time:YYYY-MM-DD}.log"),
        rotation="00:00",
        retention="90 days",
        compression="zip",
        format="{time:YYYY-MM-DD HH:mm:ss} | {level: <8} | {name}:{function}:{line} - {message}",
        level="ERROR",
        encoding="utf-8"
    )

    # 执行流程日志
    logger.add(
        str(log_path / "engine_execution_{time:YYYY-MM-DD}.log"),
        rotation="00:00",
        retention="7 days",
        compression="zip",
        format="{time:YYYY-MM-DD HH:mm:ss} | {level: <8} | {name}:{function}:{line} | trace_id={extra[trace_id]} | run_id={extra[run_id]} - {message}",
        level="INFO",
        filter=lambda record: "trace_id" in record["extra"] or "run_id" in record["extra"],
        encoding="utf-8"
    )