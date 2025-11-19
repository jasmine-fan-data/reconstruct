from typing import Any, Dict, AsyncIterator
from collections.abc import Generator as GenType

from fastapi import APIRouter
from fastapi.responses import StreamingResponse
from loguru import logger

from app.models.flow_schema import ExecuteRequest, APIResponse, ExecuteResponseData
from app.core.executor.executor import FlowExecutor
from app.core.operator_loader import load_operator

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

    约定：
    - 从 req.inputs.answer_aggregator.llm_service.stream 读取；
    """
    try:
        cfg: Dict[str, Any] = req.inputs or {}
        agg_cfg = cfg.get("answer_aggregator") or {}
        llm_cfg = agg_cfg.get("llm_service") or {}
        stream = llm_cfg.get("stream", False)
        return _bool_from_any(stream, default=False)
    except Exception as e:
        logger.warning(f"解析 stream 配置出错，按非流式处理: {e}")
        return False


@router.post("/execute", response_model=APIResponse)
async def execute_flow(req: ExecuteRequest):
    """
    统一执行入口：

    - 非流式：直接用 FlowExecutor.execute() 跑完整个 LangGraph 流程，
      所有算子（包括答案聚合）都在图里跑完，一次性返回 JSON。

    - 流式：流程拆两步：
        1）用 FlowExecutor.prepare_for_streaming_answer() 跑完前置节点，
           但跳过答案聚合算子，只做占位、路由与入参渲染；
        2）根据命中的那个答案聚合节点，调用 operator 的同一个入口函数 run/main，
           让算子内部根据 llm_service.stream 决定返回生成器，
           调度层只负责把这个生成器透传为 SSE。

    这样做到：
      - 算子入口不变（都是 run/main）；
      - 接口不变（都是 /runtime/graph/execute）；
      - 开关只有一个：llm_service.stream。
    """
    is_stream = _detect_stream_flag(req)
    logger.info(f"本次执行模式: {'stream' if is_stream else 'non-stream'}")

    executor = FlowExecutor(req.flow_json, req.inputs, req.trace_id)

    # 1. 非流式：保持原有行为不动
    if not is_stream:
        result = await executor.execute()
        return APIResponse(
            code=200,
            message="ok",
            data=ExecuteResponseData(**result),
        )

    # 2. 流式：先预跑前置节点，跳过答案聚合算子本身
    agg_node, agg_inputs = await executor.prepare_for_streaming_answer()
    if not agg_node or not agg_inputs:
        # 没命中答案聚合节点（比如流程提前结束），兜底回退为非流式，避免 500
        logger.warning("流式模式未命中答案聚合节点，回退为非流式执行。")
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

    # 通过和 NodeRunner 一样的方式加载算子入口
    operator = load_operator(agg_node.operator_id)
    logger.info(
        f"流式模式命中的答案聚合节点: {agg_node.name} ({agg_node.id}), operator_id={agg_node.operator_id}"
    )
    logger.info(f"流式模式下聚合节点实际入参: {agg_inputs}")

    # 调用算子入口（run/main），内部会根据 llm_service.stream 决定返回 dict 还是生成器
    op_result = operator(agg_inputs)

    # 如果算子入口是 async def，需要先 await 一下拿到真正结果
    if hasattr(op_result, "__await__"):
        op_result = await op_result

    async def sse_event_generator() -> AsyncIterator[str]:
        """
        直接透传算子返回的SSE数据。

        - 如果是异步生成器：直接 async for 透传；
        - 如果是同步生成器：for 循环包一层 async，逐条透传；
        - 如果是普通字符串：直接作为SSE事件发送。
        """
        try:
            # 异步生成器（有 __aiter__）
            if hasattr(op_result, "__aiter__"):
                async for chunk in op_result:
                    # 如果chunk已经是SSE格式的字符串，直接透传
                    if isinstance(chunk, str):
                        if chunk.startswith("data: "):
                            # 已经是SSE格式，确保有正确的换行
                            if not chunk.endswith("\n\n"):
                                chunk = chunk.rstrip() + "\n\n"
                            yield chunk
                        else:
                            # 不是SSE格式，包装成SSE格式
                            yield f"data: {chunk}\n\n"
                    else:
                        # 如果不是字符串，转换为JSON
                        import json
                        yield f"data: {json.dumps(chunk, ensure_ascii=False)}\n\n"
                return

            # 同步生成器
            if isinstance(op_result, GenType):
                for chunk in op_result:
                    # 如果chunk已经是SSE格式的字符串，直接透传
                    if isinstance(chunk, str):
                        if chunk.startswith("data: "):
                            # 已经是SSE格式，确保有正确的换行
                            if not chunk.endswith("\n\n"):
                                chunk = chunk.rstrip() + "\n\n"
                            yield chunk
                        else:
                            # 不是SSE格式，包装成SSE格式
                            yield f"data: {chunk}\n\n"
                    else:
                        # 如果不是字符串，转换为JSON
                        import json
                        yield f"data: {json.dumps(chunk, ensure_ascii=False)}\n\n"
                return

            # 兜底：算子没返回生成器，直接把结果打一条 SSE 出去
            import json
            if isinstance(op_result, (dict, list)):
                yield f"data: {json.dumps(op_result, ensure_ascii=False)}\n\n"
            else:
                yield f"data: {str(op_result)}\n\n"

        except Exception as e:
            logger.error(f"流式生成器出错: {e}")
            import json
            error_data = {"error": str(e), "type": "stream_error"}
            yield f"data: {json.dumps(error_data, ensure_ascii=False)}\n\n"
        finally:
            logger.info("流式响应结束")

    # 返回流式响应，直接透传算子返回的SSE数据
    return StreamingResponse(
        sse_event_generator(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        }
    )