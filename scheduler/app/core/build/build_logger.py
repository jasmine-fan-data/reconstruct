# -*- coding: utf-8 -*-

from typing import Dict, Any
from loguru import logger

from ..common.unified_logger import UnifiedLogger
from ..utils.time_utils import TimeUtils


class BuildLogger:
    """构建日志管理器"""

    SERVICE_NAME = "engine_export_whl"

    @classmethod
    def log_build_start(cls, trace_id: str, build_info: Dict[str, Any]):
        """记录构建开始"""
        unified_logger = UnifiedLogger()
        unified_logger.set_context(trace_id, service_name=cls.SERVICE_NAME)

        unified_logger.log_execution_start(
            trace_id=trace_id,
            execution_type="wheel构建",
            details={
                **build_info,
                'start_time': TimeUtils.get_formatted_time(),
                'service_name': cls.SERVICE_NAME,
            },
            service_name=cls.SERVICE_NAME
        )

        logger.info(f"[{trace_id}] 开始Wheel包构建: {build_info}")

    @classmethod
    def log_build_end(cls, trace_id: str, status: str, build_info: Dict[str, Any], duration_ms: int):
        """记录构建结束"""
        unified_logger = UnifiedLogger()

        unified_logger.log_execution_end(
            trace_id=trace_id,
            execution_type="wheel构建",
            status=status,
            duration_ms=duration_ms,
            details={
                **build_info,
                'end_time': TimeUtils.get_formatted_time(),
                'service_name': cls.SERVICE_NAME,
            },
            service_name=cls.SERVICE_NAME
        )

        logger.info(f"[{trace_id}] Wheel包构建{status}，耗时: {duration_ms}ms")

    @classmethod
    def log_build_progress(cls, trace_id: str, stage: str, message: str):
        """记录构建进度"""
        logger.info(f"[{trace_id}] [{stage}] {message}")