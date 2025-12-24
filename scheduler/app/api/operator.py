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
    logger.info(
        f"接收算子执行请求 - operator_code: {req.operator_code}, operator_type: {req.operator_type}, trace_id: {req.trace_id}")
    logger.info(f"输入参数: {json.dumps(req.inputs, ensure_ascii=False, indent=2)}")
    logger.info(f"published_path: {req.published_path}")

    # 提取operator_config中的信息用于算子加载
    operator_config = req.operator_config or {}

    # 确保将请求中的关键信息传递到operator_config中
    if req.published_path:
        operator_config['published_path'] = req.published_path
    if req.operator_version:
        operator_config['operator_version'] = req.operator_version
    if req.operators_type_name:
        operator_config['operators_type_name'] = req.operators_type_name

    logger.info(f"传递给OperatorExecutor的operator_config: {operator_config}")

    # 创建执行器，传递operator_config
    executor = OperatorExecutor(
        operator_code=req.operator_code,
        trace_id=req.trace_id,
        operator_config=operator_config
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