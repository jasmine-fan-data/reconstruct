# -*- coding: utf-8 -*-
"""
generic_filter 算子日志配置

提供统一的日志记录器，用于记录算子运行过程中的关键信息。
"""

import logging

logger = logging.getLogger(__name__)
formatter = logging.Formatter('%(asctime)s - %(name)s - %(levelname)s - %(message)s')

console = logging.StreamHandler()
console.setLevel(logging.INFO)
console.setFormatter(formatter)
logger.addHandler(console)
logger.setLevel(logging.INFO)
