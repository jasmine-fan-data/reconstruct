# -*- coding: utf-8 -*-

from typing import Dict, Any, Optional
from pydantic import BaseModel


class NodeExecutionLog(BaseModel):
    """节点执行日志"""
    node: str
    node_id: str
    operator_id: Optional[str] = None
    operator_code: Optional[str] = None
    operator_version: Optional[str] = None
    operator_type: Optional[str] = None
    status: str
    latency_ms: int
    error: Optional[str] = None
    inputs: Optional[Dict[str, Any]] = None
    output: Optional[Dict[str, Any]] = None
    start_time: Optional[str] = None
    end_time: Optional[str] = None
    is_final_output: bool = False
    operator_version_id: Optional[str] = None
    package_file_hash: Optional[str] = None
    max_retries: Optional[int] = None
    timeout_ms: Optional[int] = None
    retry_interval_ms: Optional[int] = None
    retry_count: Optional[int] = 0
    timeout_count: Optional[int] = 0


class OperatorConfig(BaseModel):
    """算子配置（用于执行）"""
    operator_code: str
    operator_version: Optional[str] = None
    operator_version_id: Optional[str] = None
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