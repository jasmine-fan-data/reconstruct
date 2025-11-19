from loguru import logger

from .state import gen_run_id, gen_trace_id
from .app_builder import AppBuilder
from .result_collector import ResultCollector
from ...core.context_manager import ContextManager


class FlowExecutor:
    def __init__(self, flow, inputs, trace_id=None):
        self.flow = flow
        self.ctx = ContextManager(inputs)
        self.run_id = gen_run_id()
        self.trace_id = gen_trace_id(trace_id)

        # 初始化每个节点的日志
        self.logs = [
            {
                "node": n.name,
                "node_id": n.id,
                "operator_id": n.operator_id,
                "status": "skipped",
                "latency_ms": 0,
                "error": None,
            }
            for n in flow.nodes
        ]

    async def execute(self):
        logger.info("===== 流程开始 =====")
        logger.info(f"Run ID: {self.run_id}")
        logger.info(f"Trace ID: {self.trace_id}")
        logger.info(f"入口节点: {self.flow.entry_node}")
        logger.info(f"输出节点（配置）: {self.flow.output_node}")
        logger.info(f"输入参数: {self.ctx.initial_inputs}")

        # 构建并运行 LangGraph 应用
        app = AppBuilder(self.flow, self.ctx, self.logs).build()

        # 这里我们不依赖 state，只是把流程完整跑完
        await app.ainvoke(
            {
                "current_node": self.flow.entry_node,
                "should_stop": False,
            }
        )

        # === 关键逻辑：根据 logs 推断最后一个真正执行成功的节点 ===
        last_success_node_id = None
        for log in self.logs:
            if log.get("status") == "success" and log.get("latency_ms", 0) > 0:
                last_success_node_id = log.get("node_id")

        # 如果没有任何成功节点，就回退到 flow.output_node
        output_node_id = last_success_node_id or self.flow.output_node

        logger.info(f"最终输出节点（实际）: {output_node_id}")

        # 使用推断出来的节点 ID 收集最终输出
        result = ResultCollector.collect(
            self.run_id,
            self.trace_id,
            output_node_id,
            self.ctx,
            self.logs,
        )

        logger.info("===== 流程结束 =====")
        logger.info(f"最终输出: {result['output']}")
        logger.info(f"执行成功: {result['success']}")

        for log in self.logs:
            logger.info(f"[节点] {log}")

        return result
