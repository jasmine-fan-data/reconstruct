# -*- coding: utf-8 -*-

import functools
from typing import Callable
from loguru import logger

from .error_response import ErrorResponseBuilder


class ErrorHandler:
    """统一异常处理器"""

    @staticmethod
    def catch_operator_error(func: Callable) -> Callable:
        """装饰器：捕获算子执行异常"""

        @functools.wraps(func)
        async def wrapper(*args, **kwargs):
            try:
                return await func(*args, **kwargs)
            except Exception as e:
                logger.error(f"算子执行异常: {e}")
                raise

        return wrapper

    @staticmethod
    def catch_api_error(func: Callable) -> Callable:
        """装饰器：捕获API异常"""

        @functools.wraps(func)
        async def wrapper(*args, **kwargs):
            try:
                return await func(*args, **kwargs)
            except Exception as e:
                logger.error(f"API执行异常: {e}")
                # 根据参数构建错误响应
                req = kwargs.get('req') or (args[0] if args else None)
                if hasattr(req, 'trace_id'):
                    trace_id = req.trace_id
                else:
                    trace_id = None

                return ErrorResponseBuilder.create_execute_error(
                    trace_id=trace_id
                )

        return wrapper

    @staticmethod
    def safe_execute(func: Callable, default_return=None, log_prefix: str = ""):
        """安全执行函数，返回默认值或异常"""
        try:
            return func()
        except Exception as e:
            logger.warning(f"{log_prefix}执行失败: {e}")
            return default_return