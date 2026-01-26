# -*- coding: utf-8 -*-

from abc import ABC, abstractmethod
from typing import Dict, Any
from loguru import logger

from .utils.time_utils import TimeUtils, ExecutionTimer
from .common.error_handler import ErrorHandler


class BaseExecutor(ABC):
    """执行器基类"""

    def __init__(self, trace_id: str = None):
        self.trace_id = trace_id or TimeUtils.gen_trace_id()
        self.run_id = TimeUtils.gen_run_id()
        self.timer = ExecutionTimer()
        self.logger = logger.bind(trace_id=self.trace_id, run_id=self.run_id)

    @abstractmethod
    async def execute(self, *args, **kwargs) -> Dict[str, Any]:
        """执行方法"""
        pass

    def _log_start(self, operation: str):
        """记录开始日志"""
        self.logger.info(f"开始执行 {operation}")
        self.timer.start()

    def _log_end(self, operation: str, success: bool = True, error: str = None):
        """记录结束日志"""
        self.timer.end()

        if success:
            self.logger.info(
                f"{operation} 执行成功 - 耗时: {self.timer.get_formatted_duration()}"
            )
        else:
            self.logger.error(
                f"{operation} 执行失败 - 耗时: {self.timer.get_formatted_duration()} - 错误: {error}"
            )

    @ErrorHandler.catch_operator_error
    async def safe_execute(self, *args, **kwargs) -> Dict[str, Any]:
        """安全执行（带异常捕获）"""
        return await self.execute(*args, **kwargs)