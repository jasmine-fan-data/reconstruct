"""
算子单独执行API
"""
import json
from typing import AsyncIterator
from collections.abc import Generator as GenType

from fastapi import APIRouter
from fastapi.responses import StreamingResponse
from loguru import logger

from ..models.flow_schema import OperatorExecuteRequest, APIResponse, OperatorExecuteResponseData
from ..core.executor.operator_executor import OperatorExecutor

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

    # 非流式执行
    if not req.stream:
        result = await executor.execute(req.inputs, stream=False)
        return APIResponse(
            code=200,
            message="ok",
            data=OperatorExecuteResponseData(**result),
        )

    # 流式执行
    try:
        # 执行并获取流式生成器
        stream_generator = await executor.execute(req.inputs, stream=True)

        async def sse_event_generator() -> AsyncIterator[str]:
            """
            算子流式响应生成器
            """
            try:
                # 发送开始事件
                start_data = {
                    "type": "start",
                    "run_id": executor.run_id,
                    "trace_id": executor.trace_id,
                    "operator_code": req.operator_code,
                    "start_time": executor.start_time
                }
                yield f"data: {json.dumps(start_data, ensure_ascii=False)}\n\n"

                # 透传算子的流式输出
                stream_content_received = False

                # 异步生成器
                if hasattr(stream_generator, "__aiter__"):
                    async for chunk in stream_generator:
                        stream_content_received = True

                        # 检查是否是 [DONE] 标记
                        if chunk == "[DONE]":
                            yield "data: [DONE]\n\n"
                            break

                        # 处理其他类型的chunk
                        if isinstance(chunk, str) and chunk.startswith("data: "):
                            json_str = chunk[6:].strip()
                            if json_str and json_str != "[DONE]":
                                try:
                                    parsed_data = json.loads(json_str)
                                    wrapped_data = {
                                        "type": "output",
                                        "data": parsed_data
                                    }
                                    yield f"data: {json.dumps(wrapped_data, ensure_ascii=False)}\n\n"
                                except json.JSONDecodeError:
                                    wrapped_data = {
                                        "type": "output",
                                        "data": json_str
                                    }
                                    yield f"data: {json.dumps(wrapped_data, ensure_ascii=False)}\n\n"
                        else:
                            wrapped_data = {
                                "type": "output",
                                "data": chunk
                            }
                            yield f"data: {json.dumps(wrapped_data, ensure_ascii=False)}\n\n"

                # 同步生成器
                elif isinstance(stream_generator, GenType):
                    for chunk in stream_generator:
                        stream_content_received = True

                        # 检查是否是 [DONE] 标记
                        if chunk == "[DONE]":
                            yield "data: [DONE]\n\n"
                            break

                        # 处理其他类型的chunk
                        if isinstance(chunk, str) and chunk.startswith("data: "):
                            json_str = chunk[6:].strip()
                            if json_str and json_str != "[DONE]":
                                try:
                                    parsed_data = json.loads(json_str)
                                    wrapped_data = {
                                        "type": "output",
                                        "data": parsed_data
                                    }
                                    yield f"data: {json.dumps(wrapped_data, ensure_ascii=False)}\n\n"
                                except json.JSONDecodeError:
                                    wrapped_data = {
                                        "type": "output",
                                        "data": json_str
                                    }
                                    yield f"data: {json.dumps(wrapped_data, ensure_ascii=False)}\n\n"
                        else:
                            wrapped_data = {
                                "type": "output",
                                "data": chunk
                            }
                            yield f"data: {json.dumps(wrapped_data, ensure_ascii=False)}\n\n"

                # 如果没有流式内容，发送最终结果
                if not stream_content_received:
                    final_data = {
                        "type": "output",
                        "data": stream_generator
                    }
                    yield f"data: {json.dumps(final_data, ensure_ascii=False)}\n\n"

                # 发送结束事件
                end_data = {
                    "type": "end",
                    "run_id": executor.run_id,
                    "trace_id": executor.trace_id,
                    "end_time": executor.end_time,
                    "latency_ms": int(
                        (executor.end_timestamp - executor.start_timestamp) * 1000) if executor.end_timestamp else 0
                }
                yield f"data: {json.dumps(end_data, ensure_ascii=False)}\n\n"
                yield "data: [DONE]\n\n"

            except Exception as e:
                logger.error(f"算子流式生成器出错: {e}")
                error_data = {
                    "type": "error",
                    "error": str(e),
                    "message": "stream_error"
                }
                yield f"data: {json.dumps(error_data, ensure_ascii=False)}\n\n"
                yield "data: [DONE]\n\n"

        # 返回流式响应
        return StreamingResponse(
            sse_event_generator(),
            media_type="text/event-stream",
            headers={
                "Cache-Control": "no-cache",
                "Connection": "keep-alive",
                "X-Accel-Buffering": "no",
            }
        )

    except Exception as e:
        logger.error(f"算子流式执行失败: {e}")
        result = await executor.execute(req.inputs, stream=False)
        return APIResponse(
            code=500,
            message=f"stream execution failed: {str(e)}",
            data=OperatorExecuteResponseData(**result),
        )