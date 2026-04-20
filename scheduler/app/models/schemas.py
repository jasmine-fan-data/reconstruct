# -*- coding: utf-8 -*-

from pydantic import BaseModel, Field
from typing import Any, Dict, List, Optional, Union


class NodeInput(BaseModel):
    """节点输入配置"""
    param_id: str
    param_name: str
    desc: str
    data_type: str
    type: str
    default_value: Any
    number_range: Dict[str, Any] = {}
    options: List[Dict[str, str]] = []
    multiple: bool = False
    placeholder: str = ""
    required: bool = True
    disabled: bool = False
    preview: bool = True
    items: List['NodeInput'] = []


# 解决循环引用
NodeInput.update_forward_refs()


class OperatorConfig(BaseModel):
    """算子配置信息"""
    operator_name: str
    operator_desc: str
    operator_version: str
    input_params: List[NodeInput] = []
    output_params: List[NodeInput] = []


class FlowNode(BaseModel):
    id: str
    operator_id: Optional[str] = None
    name: str
    operator_code: Optional[str] = None
    operator_version: Optional[str] = None
    operator_version_id: Optional[str] = None
    published_path: Optional[str] = None
    inputs: Dict[str, Any] = {}
    operator_name: Optional[str] = None
    operators_type_id: Optional[str] = None
    operators_type_name: Optional[str] = None
    package_file_hash: Optional[str] = None
    max_retries: Optional[int] = None
    timeout_ms: Optional[int] = None
    retry_interval_ms: Optional[int] = None
    node_type: Optional[str] = "operator"      # 新增字段，默认为算子节点


class FlowEdge(BaseModel):
    source: str
    target: str
    condition: Optional[str] = None


class OutputNodeItem(BaseModel):
    node_id: str
    operator_code: str


class EntryNodeItem(BaseModel):
    node_id: str
    operator_code: str


class FlowJson(BaseModel):
    nodes: List[FlowNode]
    edges: List[FlowEdge]
    entry_node: List[Union[str, EntryNodeItem]] = Field(default_factory=list)
    output_nodes: List[Union[str, OutputNodeItem]] = Field(default_factory=list)


class TemplateInfo(BaseModel):
    id: str
    name: str
    description: Optional[str] = None
    version: str


class OperatorInfo(BaseModel):
    operators_type: str
    operators_id: str
    published_path: str


class ExecuteRequest(BaseModel):
    messages: List[Dict[str, Any]]
    flow_json: FlowJson
    template: TemplateInfo
    trace_id: Optional[str] = None
    operators: List[OperatorInfo] = []
    stream: bool = False


class APIResponse(BaseModel):
    code: int = 200
    message: str = "ok"
    data: Any = None


class ExecuteResponseData(BaseModel):
    run_id: str
    trace_id: str
    status: str
    start_time: str
    end_time: str
    latency_ms: int
    messages: List[Dict[str, Any]]
    output: Dict[str, Any]
    logs: List[Any]
    flow_json: Optional[Dict[str, Any]] = None
    template: Optional[Dict[str, Any]] = None


class OperatorExecuteRequest(BaseModel):
    """算子单独执行请求"""
    trace_id: Optional[str] = None
    operator_code: str
    operator_type: Optional[str] = None
    operator_id: Optional[str] = None
    operator_name: Optional[str] = None
    operator_version: Optional[str] = None
    operator_version_id: Optional[str] = None
    published_path: Optional[str] = None
    operators_type_id: Optional[str] = None
    operators_type_name: Optional[str] = None
    inputs: Dict[str, Any] = Field(default_factory=dict)
    package_file_hash: Optional[str] = None


class OperatorExecuteResponseData(BaseModel):
    """算子单独执行响应数据"""
    run_id: str
    trace_id: str
    status: str
    start_time: str
    end_time: str
    latency_ms: int
    operator_code: str
    operator_type: Optional[str] = None
    operator_version: Optional[str] = None
    output: Dict[str, Any]
    inputs: Dict[str, Any]
    logs: Optional[List[Dict[str, Any]]] = None
    error: Optional[str] = None


class RouterConstants:
    """路由相关常量"""
    FLOW_END = "flow_end"
    ROUTE_CONDITION_TRUE = "route_condition_true"
    ROUTE_CONDITION_FALSE = "route_condition_false"