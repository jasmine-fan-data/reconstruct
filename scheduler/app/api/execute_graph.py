# -*- coding: utf-8 -*-

import asyncio
import json
from fastapi import APIRouter, Request
from fastapi.responses import StreamingResponse
from loguru import logger

from ..models.schemas import ExecuteRequest, APIResponse, ExecuteResponseData
from ..core.template.template_executor import TemplateExecutor
from ..core.common.unified_logger import log_flow_execution

router = APIRouter(prefix="/runtime/graph", tags=["runtime"])


@router.post("/execute")
@log_flow_execution
async def execute_flow(req: ExecuteRequest, request: Request = None):
    """
    执行流程，支持普通响应或SSE流式响应
    """
    logger.info(f"接收执行请求，Trace ID: {req.trace_id}, stream={req.stream}")
    logger.info(f"流程包含 {len(req.flow_json.nodes)} 个节点，{len(req.flow_json.edges)} 条边")
    logger.info(f"入口节点: {req.flow_json.entry_node}")
    logger.info(f"输出节点: {req.flow_json.output_nodes}")

    # 非流式模式
    if not req.stream:
        executor = TemplateExecutor(
            req.flow_json,
            req.messages,
            req.trace_id,
            template=req.template,
            operators=req.operators
        )
        logger.info(f"执行器实际使用的Trace ID: {executor.trace_id}")
        result = await executor.execute()
        return APIResponse(
            code=200,
            message="ok",
            data=ExecuteResponseData(**result),
        )

    # 流式模式
    queue = asyncio.Queue()

    async def stream_callback(log_data: dict):
        """节点完成时的回调，将日志放入队列"""
        await queue.put(log_data)

    # 创建执行器并传入回调
    executor = TemplateExecutor(
        req.flow_json,
        req.messages,
        req.trace_id,
        template=req.template,
        operators=req.operators,
        stream_callback=stream_callback
    )
    logger.info(f"流式执行器实际使用的Trace ID: {executor.trace_id}")

    # 后台执行任务
    execute_task = asyncio.create_task(executor.execute())

    # 结果返回的排除字段列表，如logs
    EXCLUDE_FIELDS = []

    async def event_generator():
        """SSE事件生成器"""
        # 发送流程开始事件
        yield f"data: {json.dumps({'type': 'flow_start', 'trace_id': executor.trace_id, 'run_id': executor.run_id}, ensure_ascii=False)}\n\n"

        # 循环从队列中获取节点日志，直到执行完成
        while not execute_task.done() or not queue.empty():
            if request is not None and await request.is_disconnected():
                logger.info(f"客户端已断开，取消执行任务: {executor.trace_id}")
                execute_task.cancel()
                break

            try:
                log_data = await asyncio.wait_for(queue.get(), timeout=0.1)
                # 若事件已自带 type（如 llm_chunk / llm_chunk_start / llm_chunk_end）则原样输出，
                # 否则保持兼容：把节点完成日志包装为 node_complete
                if isinstance(log_data, dict) and 'type' in log_data:
                    yield f"data: {json.dumps(log_data, ensure_ascii=False)}\n\n"
                else:
                    yield f"data: {json.dumps({'type': 'node_complete', **log_data}, ensure_ascii=False)}\n\n"
            except asyncio.TimeoutError:
                continue

        # 获取执行最终结果
        try:
            result = await execute_task
            filtered_result = {k: v for k, v in result.items() if k not in EXCLUDE_FIELDS}
            yield f"data: {json.dumps({'type': 'flow_end', 'result': filtered_result}, ensure_ascii=False)}\n\n"
        except asyncio.CancelledError:
            logger.warning(f"流式执行被取消: {executor.trace_id}")
            yield f"data: {json.dumps({'type': 'error', 'message': '执行被取消'}, ensure_ascii=False)}\n\n"
        except Exception as e:
            logger.error(f"流式执行异常: {e}")
            yield f"data: {json.dumps({'type': 'error', 'message': str(e)}, ensure_ascii=False)}\n\n"

        yield "data: [DONE]\n\n"

    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache, no-transform",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        }
    )