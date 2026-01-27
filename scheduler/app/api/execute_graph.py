# -*- coding: utf-8 -*-

from fastapi import APIRouter
from loguru import logger

from ..models.schemas import ExecuteRequest, APIResponse, ExecuteResponseData
from ..core.template.template_executor import TemplateExecutor
from ..core.common.unified_logger import log_flow_execution

router = APIRouter(prefix="/runtime/graph", tags=["runtime"])


@router.post("/execute", response_model=APIResponse)
@log_flow_execution
async def execute_flow(req: ExecuteRequest):
    """
    执行流程
    """
    logger.info(f"接收执行请求，Trace ID: {req.trace_id}")
    logger.info(f"流程包含 {len(req.flow_json.nodes)} 个节点，{len(req.flow_json.edges)} 条边")
    logger.info(f"入口节点: {req.flow_json.entry_node}")
    logger.info(f"输出节点: {req.flow_json.output_nodes}")

    # 创建执行器
    executor = TemplateExecutor(
        req.flow_json,
        req.messages,
        req.trace_id,
        template=req.template,
        operators=req.operators
    )

    # 记录最终使用的trace_id
    logger.info(f"执行器实际使用的Trace ID: {executor.trace_id}")

    # 执行流程
    result = await executor.execute()
    return APIResponse(
        code=200,
        message="ok",
        data=ExecuteResponseData(**result),
    )