# -*- coding: utf-8 -*-

from typing import Dict, Any, Optional
from pydantic import BaseModel

from .schemas import OperatorExecuteResponseData
from ..core.common.utils import gen_run_id, gen_trace_id
from ..core.common.constants import ExecutionStatus


class NodeExecutionLog(BaseModel):
    """节点执行日志"""
    node: str
    node_id: str
    operator_id: str
    operator_code: str
    operator_version: str
    operator_type: str
    status: str
    latency_ms: int
    error: Optional[str] = None
    inputs: Optional[Dict[str, Any]] = None
    output: Optional[Dict[str, Any]] = None
    start_time: Optional[str] = None
    end_time: Optional[str] = None
    is_final_output: bool = False


class OperatorConfig(BaseModel):
    """算子配置（用于执行）"""
    operator_code: str
    operator_version: Optional[str] = None
    published_path: Optional[str] = None
    operators_type_name: Optional[str] = None
    operator_id: Optional[str] = None
    operator_name: Optional[str] = None


class ExecutionResult(BaseModel):
    """执行结果"""
    run_id: str
    trace_id: str
    status: str
    start_time: str
    end_time: str
    latency_ms: int
    messages: Optional[list] = None
    output: Dict[str, Any]
    logs: list
    template: Optional[Dict[str, Any]] = None
    flow_json: Optional[Dict[str, Any]] = None


class ErrorResponseBuilder:
    @staticmethod
    def create_execute_error(
            code: int = 500,
            message: str = "Internal error",
            trace_id: str = None,
            run_id: str = None,
            messages: list = None,
            template: Dict[str, Any] = None,
            flow_json: Dict[str, Any] = None
    ) -> ExecutionResult:
        """创建统一的执行错误响应"""
        return ExecutionResult(
            run_id=run_id or gen_run_id(),
            trace_id=trace_id or gen_trace_id(),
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
            code: int = 500,
            message: str = "Operator execution failed",
            trace_id: str = None,
            run_id: str = None,
            operator_code: str = None,
            operator_version: str = None,
            inputs: Dict[str, Any] = None
    ) -> OperatorExecuteResponseData:
        """创建算子执行错误响应"""
        return OperatorExecuteResponseData(
            run_id=run_id or gen_run_id(),
            trace_id=trace_id or gen_trace_id(),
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