from __future__ import annotations

from typing import Dict, Any, List, TypedDict, Optional
import time
import uuid

from loguru import logger
from langgraph.graph import StateGraph

from ..models.flow_schema import FlowJson
from .context_manager import ContextManager
from .operator_loader import load_operator


class GraphState(TypedDict):
    """LangGraph 运行时状态。

    当前仅记录节点执行日志。
    """
    logs: List[Dict[str, Any]]


def generate_run_id() -> str:
    return f"run-{int(time.time() * 1000)}-{uuid.uuid4().hex[:8]}"


def ensure_trace_id(trace_id: Optional[str]) -> str:
    return trace_id or f"trace-{uuid.uuid4().hex[:8]}"


class LangGraphExecutor:
    """基于 LangGraph 的通用执行调度器。

    - 输入：flow_json + 初始上下文 inputs
    - 节点：统一调用算子函数（operator_loader.load_operator）
    - 模板：节点 inputs 中支持 {{ }} 语法，基于 ContextManager 渲染
    - 输出：最终上下文 + 节点执行日志
    """

    def __init__(self, flow: FlowJson, inputs: Dict[str, Any], trace_id: Optional[str] = None) -> None:
        self.flow = flow
        self.ctx = ContextManager(initial=inputs)
        self.trace_id = ensure_trace_id(trace_id)
        self.run_id = generate_run_id()

    def _build_app(self):
        builder = StateGraph(GraphState)

        # 为每个节点构建 LangGraph 节点
        for node in self.flow.nodes:
            operator_func = load_operator(node.operator_id)

            async def make_node(node=node, operator_func=operator_func):
                async def _node(state: GraphState) -> GraphState:
                    start_ms = int(time.time() * 1000)
                    status = "success"
                    error: str | None = None

                    logger.info(
                        "start node, run_id=%s, trace_id=%s, node_id=%s, operator_id=%s",
                        self.run_id,
                        self.trace_id,
                        node.id,
                        node.operator_id,
                    )

                    try:
                        resolved_inputs = self.ctx.render_value(node.inputs)
                        result = operator_func(resolved_inputs)
                        if hasattr(result, "__await__"):
                            # 兼容未来可能的 async 算子
                            result = await result  # type: ignore[assignment]
                        if not isinstance(result, dict):
                            raise ValueError("operator must return Dict[str, Any]")
                        self.ctx.update(result)
                    except Exception as e:
                        status = "fail"
                        error = str(e)
                        logger.error(
                            "node execute failed, run_id=%s, node_id=%s, err=%r",
                            self.run_id,
                            node.id,
                            e,
                        )
                        # 抛出异常让 LangGraph 中断整个流程
                        raise

                    latency_ms = int(time.time() * 1000) - start_ms
                    state.setdefault("logs", [])
                    state["logs"].append(
                        {
                            "node": node.name,
                            "node_id": node.id,
                            "operator_id": node.operator_id,
                            "status": status,
                            "latency_ms": latency_ms,
                            "error": error,
                        }
                    )
                    logger.info(
                        "finish node, run_id=%s, node_id=%s, status=%s, latency_ms=%s",
                        self.run_id,
                        node.id,
                        status,
                        latency_ms,
                    )
                    return state

                return _node

            builder.add_node(node.id, make_node())

        # 添加边
        for edge in self.flow.edges:
            builder.add_edge(edge.source, edge.target)

        # 入口 / 结束节点
        builder.set_entry_point(self.flow.entry_node)
        builder.set_finish_point(self.flow.output_node)

        app = builder.compile()
        return app

    async def execute(self) -> Dict[str, Any]:
        app = self._build_app()
        initial_state: GraphState = {"logs": []}

        logger.info(
            "start langgraph execution, run_id=%s, trace_id=%s, entry=%s, output=%s",
            self.run_id,
            self.trace_id,
            self.flow.entry_node,
            self.flow.output_node,
        )

        final_state = await app.ainvoke(initial_state)

        logs = final_state.get("logs", [])
        output_context = self.ctx.data

        logger.info(
            "finish langgraph execution, run_id=%s, trace_id=%s, status=%s",
            self.run_id,
            self.trace_id,
            "success",
        )

        return {
            "run_id": self.run_id,
            "trace_id": self.trace_id,
            "output": output_context,
            "logs": logs,
        }
