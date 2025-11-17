from __future__ import annotations
from typing import Dict, List, Optional, Any
from pydantic import BaseModel, Field


class FlowNode(BaseModel):
    id: str
    name: str
    operator_id: int
    inputs: Dict[str, Any] = Field(default_factory=dict)
    outputs: List[str] = Field(default_factory=list)


class FlowEdge(BaseModel):
    source: str
    target: str


class FlowJson(BaseModel):
    nodes: List[FlowNode]
    edges: List[FlowEdge]
    entry_node: str
    output_node: str


class ExecuteRequest(BaseModel):
    template_id: int
    template_version_id: int
    flow_json: FlowJson
    inputs: Dict[str, Any]
    trace_id: Optional[str] = None


class NodeLog(BaseModel):
    node: str
    node_id: str
    operator_id: int
    status: str
    latency_ms: int
    error: Optional[str] = None


class ExecuteResponseData(BaseModel):
    run_id: str
    trace_id: str
    output: Dict[str, Any]
    logs: List[NodeLog]


class APIResponse(BaseModel):
    code: int = 200
    message: str = "ok"
    data: Optional[Any] = None
