# -*- coding: utf-8 -*-
"""
日志模块

配置日志记录器，提供统一的日志接口。
"""

import sys
from loguru import logger

# 移除默认的 handler
logger.remove()

# 添加控制台输出 handler
logger.add(
    sys.stdout,
    format="<green>{time:YYYY-MM-DD HH:mm:ss}</green> | <level>{level: <8}</level> | <cyan>{name}</cyan>:<cyan>{function}</cyan>:<cyan>{line}</cyan> - <level>{message}</level>",
    level="INFO",
    colorize=True
)
