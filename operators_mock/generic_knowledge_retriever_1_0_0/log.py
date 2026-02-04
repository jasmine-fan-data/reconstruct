# -*- coding: utf-8 -*-

from loguru import logger

# 配置日志格式
logger.add(
    sink=lambda msg: print(msg, end=""),
    format="{time:YYYY-MM-DD HH:mm:ss} | {level} | {message}",
    level="DEBUG"
)
