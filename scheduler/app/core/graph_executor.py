from __future__ import annotations
from typing import Dict, Any, TypedDict, Optional
import time
import uuid

from loguru import logger
from langgraph.graph import StateGraph

from ..models.flow_schema import FlowJson
from .context_manager import ContextManager
from .operator_loader import load_operator


class GraphState(TypedDict):
    """
    不在 state 中存日志，避免 LangGraph channel 冲突。
    """
    pass


def generate_run_id() -> str:
    return f"run-{int(time.time() * 1000)}-{uuid.uuid4().hex[:8]}"


def ensure_trace_id(trace_id: Optional[str]) -> str:
    return trace_id or f"trace-{uuid.uuid4().hex[:8]}"


class LangGraphExecutor:
    """
    LangGraph 执行器
    """

    def __init__(self, flow: FlowJson, inputs: Dict[str, Any], trace_id: Optional[str] = None):
        self.flow = flow
        self.ctx = ContextManager(inputs)
        self.trace_id = ensure_trace_id(trace_id)
        self.run_id = generate_run_id()

        # 日志存储在本地，不放在 state 里
        self.node_logs = []

    def _build_app(self):
        builder = StateGraph(GraphState)

        for node in self.flow.nodes:
            operator_func = load_operator(node.operator_id)

            def make_node(node=node, operator_func=operator_func):

                async def run_node(state: GraphState) -> GraphState:
                    start_ms = int(time.time() * 1000)
                    status = "success"
                    error = None

                    try:
                        # 渲染 inputs 的变量（例如 ${rewritten_query}）
                        resolved_inputs = self.ctx.render_value(node.inputs)

                        # 运行算子
                        result = operator_func(resolved_inputs)

                        # 支持 async 算子
                        if hasattr(result, "__await__"):
                            result = await result

                        if not isinstance(result, dict):
                            raise RuntimeError(f"operator {node.operator_id} must return dict")

                        # 保存该节点输出，不再写入一个全局的大 ctx.data
                        self.ctx.set_node_output(node.id, result)

                    except Exception as e:
                        status = "fail"
                        error = str(e)
                        logger.error(f"[node:{node.id}] failed: {e}")
                        raise

                    finally:
                        latency = int(time.time() * 1000) - start_ms
                        self.node_logs.append(
                            {
                                "node": node.name,
                                "node_id": node.id,
                                "operator_id": node.operator_id,
                                "status": status,
                                "latency_ms": latency,
                                "error": error,
                            }
                        )

                    return state

                return run_node

            builder.add_node(node.id, make_node())

        # 添加边
        for edge in self.flow.edges:
            builder.add_edge(edge.source, edge.target)

        builder.set_entry_point(self.flow.entry_node)
        builder.set_finish_point(self.flow.output_node)

        return builder.compile()

    async def execute(self):
        """
        执行整个 Flow

        返回结构专门给 runtime.py 用：
        {
          "run_id": ...,
          "trace_id": ...,
          "output": <最终输出节点的结果>,
          "logs": [ ... 节点日志 ... ]
        }
        """
        app = self._build_app()
        # 这里 state 不需要携带业务数据，传空 dict 即可
        await app.ainvoke({})

        # 最终输出 = output_node 对应算子的输出
        final_output = self.ctx.get_node_output(self.flow.output_node)

        return {
            "run_id": self.run_id,
            "trace_id": self.trace_id,
            "output": final_output,
            "logs": self.node_logs,
        }
