from pydantic import BaseModel
from typing import Any, Dict, List, Optional


class FlowNode(BaseModel):
    id: str
    name: str
    operator_id: int
    inputs: Dict[str, Any] = {}


class FlowEdge(BaseModel):
    source: str
    target: str
    condition: Optional[str] = None


class FlowJson(BaseModel):
    nodes: List[FlowNode]
    edges: List[FlowEdge]
    entry_node: str
    output_node: str


class TemplateInfo(BaseModel):
    id: int
    name: str
    description: str
    version: str


class ExecuteRequest(BaseModel):
    inputs: Dict[str, Any]
    flow_json: FlowJson
    template: TemplateInfo
    trace_id: Optional[str] = None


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
    input: Dict[str, Any]
    output: Dict[str, Any]
    logs: List[Any]
    flow_json: Optional[Dict[str, Any]] = None
    template: TemplateInfo