# -*- coding: utf-8 -*-

import logging
import sys

# 配置日志
logger = logging.getLogger("result_formatter")
logger.setLevel(logging.INFO)

# 控制台输出
console_handler = logging.StreamHandler(sys.stdout)
console_handler.setLevel(logging.INFO)

# 日志格式
formatter = logging.Formatter(
    '%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    datefmt='%Y-%m-%d %H:%M:%S'
)
console_handler.setFormatter(formatter)

# 添加处理器
if not logger.handlers:
    logger.addHandler(console_handler)


