import json
from fastapi import APIRouter
from loguru import logger

from ..models.schemas import OperatorExecuteRequest, APIResponse, OperatorExecuteResponseData
from ..models.base import OperatorConfig
from ..core.operator.operator_executor import OperatorExecutor

router = APIRouter(prefix="/runtime/operator", tags=["operator"])


@router.post("/execute", response_model=APIResponse)
async def execute_operator(req: OperatorExecuteRequest):
    """
    单独执行算子
    """
    logger.info(
        f"接收算子执行请求 - operator_code: {req.operator_code}, trace_id: {req.trace_id}")
    logger.info(f"输入参数: {json.dumps(req.inputs, ensure_ascii=False, indent=2)}")

    # 构建算子配置
    operator_config = OperatorConfig(
        operator_code=req.operator_code,
        operator_version=req.operator_version,
        published_path=req.published_path,
        operators_type_name=req.operators_type_name,
        operator_id=req.operator_id,
        operator_name=req.operator_name
    )

    # 创建执行器
    executor = OperatorExecutor(
        operator_config=operator_config,
        trace_id=req.trace_id
    )

    # 执行算子
    result = await executor.execute(req.inputs)

    # 构建响应数据
    response_data = OperatorExecuteResponseData(**result)

    return APIResponse(
        code=200,
        message="ok",
        data=response_data,
    )