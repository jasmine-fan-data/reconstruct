from typing import Dict, Any, List
from pydantic import BaseModel


class RuntimeNodeLog(BaseModel):
    node: str
    node_id: str
    operator_id: int
    status: str
    latency_ms: int


class RuntimeResult(BaseModel):
    run_id: str
    trace_id: str
    output: Dict[str, Any]
    logs: List[RuntimeNodeLog]
