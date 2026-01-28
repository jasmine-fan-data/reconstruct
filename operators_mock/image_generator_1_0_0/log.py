# -*- coding: utf-8 -*-
"""
日志配置模块

提供统一的日志记录器配置。
"""

import logging

logger = logging.getLogger(__name__)
formatter = logging.Formatter('%(asctime)s - %(name)s - %(levelname)s - %(message)s')

console = logging.StreamHandler()
console.setLevel(logging.INFO)
console.setFormatter(formatter)
logger.addHandler(console)
logger.setLevel(logging.INFO)
