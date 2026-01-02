# -*- coding: utf-8 -*-

from typing import Dict, Any

from .utils import TimeUtils
from ...models.schemas import OperatorExecuteResponseData
from ...core.common.constants import ExecutionStatus


class ErrorResponseBuilder:
    @staticmethod
    def create_execute_error(
            trace_id: str = None,
            run_id: str = None,
            messages: list = None,
            template: Dict[str, Any] = None,
            flow_json: Dict[str, Any] = None
    ):
        """创建统一的执行错误响应"""
        from ...models.base import ExecutionResult
        return ExecutionResult(
            run_id=run_id or TimeUtils.gen_run_id(),
            trace_id=trace_id or TimeUtils.gen_trace_id(),
            status="error",
            start_time=None,
            end_time=None,
            latency_ms=0,
            messages=messages or [],
            output={},
            logs=[],
            template=template,
            flow_json=flow_json
        )

    @staticmethod
    def create_operator_error(
            message: str = "Operator execution failed",
            trace_id: str = None,
            run_id: str = None,
            operator_code: str = None,
            operator_version: str = None,
            inputs: Dict[str, Any] = None
    ):
        """创建算子执行错误响应"""
        return OperatorExecuteResponseData(
            run_id=run_id or TimeUtils.gen_run_id(),
            trace_id=trace_id or TimeUtils.gen_trace_id(),
            status=ExecutionStatus.FAIL,
            start_time=None,
            end_time=None,
            latency_ms=0,
            operator_code=operator_code or "unknown",
            operator_version=operator_version or "unknown",
            output={},
            inputs=inputs or {},
            logs=[],
            error=message
        )