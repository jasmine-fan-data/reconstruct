import json
from fastapi import APIRouter
from loguru import logger

from ..models.flow_schema import OperatorExecuteRequest, APIResponse, OperatorExecuteResponseData
from ..core.operator.operator_executor import OperatorExecutor

router = APIRouter(prefix="/runtime/operator", tags=["operator"])


@router.post("/execute", response_model=APIResponse)
async def execute_operator(req: OperatorExecuteRequest):
    """
    单独执行算子
    """
    logger.info(f"接收算子执行请求 - operator_code: {req.operator_code}, trace_id: {req.trace_id}")
    logger.info(f"输入参数: {json.dumps(req.inputs, ensure_ascii=False, indent=2)}")

    # 创建执行器
    executor = OperatorExecutor(
        operator_code=req.operator_code,
        trace_id=req.trace_id
    )

    # 执行算子
    result = await executor.execute(req.inputs)
    return APIResponse(
        code=200,
        message="ok",
        data=OperatorExecuteResponseData(**result),
    )