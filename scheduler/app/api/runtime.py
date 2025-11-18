from fastapi import APIRouter
from app.core.executor.executor import FlowExecutor
from app.models.flow_schema import ExecuteRequest, APIResponse, ExecuteResponseData

router = APIRouter(prefix="/runtime/graph")


@router.post("/execute", response_model=APIResponse)
async def exec_flow(req: ExecuteRequest):
    executor = FlowExecutor(req.flow_json, req.inputs, req.trace_id)
    result = await executor.execute()
    return APIResponse(code=200, message="ok", data=ExecuteResponseData(**result))
