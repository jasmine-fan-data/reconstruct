from fastapi import APIRouter
from app.models.flow_schema import ExecuteRequest, APIResponse, ExecuteResponseData
from app.core.executor import DAGExecutor

router = APIRouter(prefix="/runtime/graph", tags=["runtime"])


@router.post("/execute", response_model=APIResponse)
async def execute_graph(req: ExecuteRequest):
    executor = DAGExecutor(
        flow=req.flow_json,
        inputs=req.inputs,
        trace_id=req.trace_id,
    )
    result = await executor.execute(
        template_id=req.template_id,
        template_version_id=req.template_version_id,
    )
    data = ExecuteResponseData(
        run_id=result["run_id"],
        trace_id=result["trace_id"],
        output=result["output"],
        logs=result["logs"],
    )
    return APIResponse(code=200, message="ok", data=data)
