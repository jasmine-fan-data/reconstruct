from typing import Any, Dict, AsyncIterator
from collections.abc import Generator as GenType
import time
import json

from fastapi import APIRouter
from fastapi.responses import StreamingResponse
from loguru import logger

from ..models.flow_schema import ExecuteRequest, APIResponse, ExecuteResponseData
from ..core.executor.executor import FlowExecutor
from ..core.executor.node_runner import NodeRunner

router = APIRouter(prefix="/runtime/graph", tags=["runtime"])


def _bool_from_any(value: Any, default: bool = False) -> bool:
    """
    将各种形式的布尔配置统一转换为 bool。
    支持: True/False, "true"/"false", 1/0 等。
    """
    if isinstance(value, bool):
        return value
    if value is None:
        return default

    s = str(value).strip().lower()
    if s in {"1", "true", "yes", "y", "on"}:
        return True
    if s in {"0", "false", "no", "n", "off"}:
        return False
    return default


def _detect_stream_flag(req: ExecuteRequest) -> bool:
    """
    根据 inputs 中的配置判断是否走流式。

    查找规则：
    1. 遍历所有节点，检查节点的llm_service.stream配置
    2. 如果没有找到明确的stream配置，返回False
    """
    try:
        # 遍历所有节点查找流式配置
        for node in req.flow_json.nodes:
            node_inputs = node.inputs or {}
            llm_cfg = node_inputs.get("llm_service")

            if isinstance(llm_cfg, dict):
                stream = llm_cfg.get("stream")
                if stream is not None:
                    return _bool_from_any(stream, default=False)

            # 检查全局输入中该节点的配置
            node_name_in_inputs = node.name.replace(" ", "_").lower()
            if node_name_in_inputs in req.inputs:
                node_global_cfg = req.inputs[node_name_in_inputs]
                if isinstance(node_global_cfg, dict):
                    global_llm_cfg = node_global_cfg.get("llm_service")
                    if isinstance(global_llm_cfg, dict):
                        stream = global_llm_cfg.get("stream")
                        if stream is not None:
                            return _bool_from_any(stream, default=False)

        return False
    except Exception as e:
        logger.warning(f"解析 stream 配置出错，按非流式处理: {e}")
        return False


@router.post("/execute", response_model=APIResponse)
async def execute_flow(req: ExecuteRequest):
    """
    统一执行入口：
    - 非流式：直接用 FlowExecutor.execute() 跑完整个 LangGraph 流程
    - 流式：流程拆两步，先跑前置节点，然后单独处理配置了流式的算子
    """
    logger.info(f"接收执行请求，Trace ID: {req.trace_id}")
    logger.info(f"流程包含 {len(req.flow_json.nodes)} 个节点，{len(req.flow_json.edges)} 条边")
    logger.info(f"入口节点: {req.flow_json.entry_node}")
    logger.info(f"输出节点: {req.flow_json.output_nodes}")

    is_stream = _detect_stream_flag(req)
    logger.info(f"本次执行模式: {'stream' if is_stream else 'non-stream'}")

    # 创建执行器
    executor = FlowExecutor(
        req.flow_json,
        req.inputs,
        req.trace_id,
        template=req.template,
        operators=req.operators
    )

    # 记录最终使用的trace_id
    logger.info(f"执行器实际使用的Trace ID: {executor.trace_id}")

    # 1. 非流式：保持原有行为不动
    if not is_stream:
        result = await executor.execute()
        return APIResponse(
            code=200,
            message="ok",
            data=ExecuteResponseData(**result),
        )

    # 2. 流式：先预跑前置节点，跳过配置了流式的节点
    agg_node, agg_inputs = await executor.prepare_for_streaming_answer()
    if not agg_node or not agg_inputs:
        # 没命中流式节点（比如流程提前结束），兜底回退为非流式，避免 500
        logger.warning("流式模式未找到流式节点，回退为非流式执行。")
        result = await executor.execute()
        return APIResponse(
            code=200,
            message="ok",
            data=ExecuteResponseData(**result),
        )

    # 确保下游算子拿到的是 stream=True，按流式逻辑处理
    llm_cfg = agg_inputs.get("llm_service")
    if isinstance(llm_cfg, dict):
        llm_cfg["stream"] = True

    logger.info(
        f"流式模式命中的节点: {agg_node.name} ({agg_node.id}), operator_id={agg_node.operator_id}"
    )
    logger.info(f"流式模式下节点实际入参: {agg_inputs}")

    # 动态加载算子

    runner = NodeRunner(executor.ctx, executor.logs)
    operator = runner._load_operator(agg_node)

    # 调用算子入口
    op_result = operator(agg_inputs)

    # 如果算子入口是 async def，需要先 await 一下拿到真正结果
    if hasattr(op_result, "__await__"):
        op_result = await op_result

    async def sse_event_generator() -> AsyncIterator[str]:
        """
        流式响应生成器，包含：
        1. 先发送执行日志（包含模板信息）
        2. 然后透传算子的流式输出
        3. 最后发送 [DONE] 标记结束
        """
        try:
            # 计算精确的总耗时（毫秒）
            stream_end_timestamp = time.time()
            total_duration_ms = int((stream_end_timestamp - executor.start_timestamp) * 1000)

            # 判断整体执行状态
            execution_status = "success" if all(log.get("status") != "fail" for log in executor.logs) else "fail"

            # 构建模板信息
            template_info = executor._get_template_info()

            # 第一步：发送执行日志（包含模板信息）
            initial_data = {
                "type": "logs",
                "run_id": executor.run_id,
                "trace_id": executor.trace_id,
                "status": execution_status,
                "start_time": executor.start_time,
                "end_time": executor.end_time,
                "latency_ms": total_duration_ms,
                "input": executor.original_input,
                "logs": executor.logs,
                "template": template_info.get("template"),
                "flow_json": template_info.get("flow_json")
            }
            yield f"data: {json.dumps(initial_data, ensure_ascii=False)}\n\n"

            # 第二步：透传算子的流式输出
            stream_content_received = False
            received_done = False

            # 异步生成器（有 __aiter__）
            if hasattr(op_result, "__aiter__"):
                async for chunk in op_result:
                    stream_content_received = True

                    # 检查是否是 [DONE] 标记
                    if chunk == "[DONE]":
                        received_done = True
                        yield "data: [DONE]\n\n"
                        break

                    # 检查是否是包含 [DONE] 的SSE格式
                    if isinstance(chunk, str) and "data: [DONE]" in chunk:
                        received_done = True
                        yield "data: [DONE]\n\n"
                        break

                    # 处理其他类型的chunk - 所有chunk都包装为output类型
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
            elif isinstance(op_result, GenType):
                for chunk in op_result:
                    stream_content_received = True

                    # 检查是否是 [DONE] 标记
                    if chunk == "[DONE]":
                        received_done = True
                        yield "data: [DONE]\n\n"
                        break

                    # 检查是否是包含 [DONE] 的SSE格式
                    if isinstance(chunk, str) and "data: [DONE]" in chunk:
                        received_done = True
                        yield "data: [DONE]\n\n"
                        break

                    # 处理其他类型的chunk - 所有chunk都包装为output类型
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

            # 第三步：如果没有流式内容，发送最终结果；
            if not stream_content_received:
                final_data = {
                    "type": "output",
                    "data": op_result
                }
                yield f"data: {json.dumps(final_data, ensure_ascii=False)}\n\n"

            # 第四步：只有在没有收到 [DONE] 标记的情况下才发送结束标记
            if not received_done:
                yield "data: [DONE]\n\n"

        except Exception as e:
            logger.error(f"流式生成器出错: {e}")
            error_data = {
                "type": "error",
                "error": str(e),
                "message": "stream_error"
            }
            yield f"data: {json.dumps(error_data, ensure_ascii=False)}\n\n"
            yield "data: [DONE]\n\n"
        finally:
            logger.info("流式响应结束")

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