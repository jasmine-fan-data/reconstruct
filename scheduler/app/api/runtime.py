from fastapi import APIRouter
from ..models import ExecuteRequest, APIResponse, ExecuteResponseData
from ..core.graph_executor import LangGraphExecutor

router = APIRouter(prefix="/runtime/graph", tags=["runtime"])


@router.post("/execute", response_model=APIResponse)
async def execute_graph(req: ExecuteRequest):
    """统一执行入口。

    - 经过编排的算子：传入多节点 flow_json
    - 未编排的算子：传入单节点 flow_json
    """
    executor = LangGraphExecutor(
        flow=req.flow_json,
        inputs=req.inputs,
        trace_id=req.trace_id,
    )
    result = await executor.execute()

    data = ExecuteResponseData(
        run_id=result["run_id"],
        trace_id=result["trace_id"],
        output=result["output"],
        logs=result["logs"],
    )

    return APIResponse(code=200, message="ok", data=data)
