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
           但跳过 operator_id=7 的答案聚合算子，只做占位、路由与入参渲染；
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

    # 确保下游算子拿到的是 stream=True，让它自己按流式逻辑处理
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

    async def event_generator() -> AsyncIterator[Any]:
        """
        把算子返回的结果统一转成异步生成器：

        - 如果是异步生成器：直接 async for 透传；
        - 如果是同步生成器：for 循环包一层 async，逐条透传；
        - 如果是普通 dict/字符串：兜底包一条 SSE 发出去。
        """
        # 异步生成器（有 __aiter__）
        if hasattr(op_result, "__aiter__"):
            async for chunk in op_result:  # type: ignore[attr-defined]
                yield chunk
            return

        # 同步生成器
        if isinstance(op_result, GenType):
            for chunk in op_result:
                yield chunk
            return

        # 兜底：算子没返回生成器，直接把结果打一条 SSE 出去，方便排查
        import json

        try:
            line = "data: " + json.dumps(op_result, ensure_ascii=False) + "\n\n"
        except TypeError:
            # 实在无法 JSON 化，就强转成字符串
            line = f"data: {str(op_result)}\n\n"
        yield line

    # 注意：当返回 StreamingResponse 时，FastAPI 不会再套用 APIResponse 的模型校验，
    # 所以一个接口里同时支持 JSON 和 SSE 是没问题的。
    return StreamingResponse(event_generator(), media_type="text/event-stream")
