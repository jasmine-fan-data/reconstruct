from .state import gen_run_id, gen_trace_id
from .app_builder import AppBuilder
from .result_collector import ResultCollector
from ...core.context_manager import ContextManager
from loguru import logger


class FlowExecutor:
    def __init__(self, flow, inputs, trace_id=None):
        self.flow = flow
        self.ctx = ContextManager(inputs)
        self.run_id = gen_run_id()
        self.trace_id = gen_trace_id(trace_id)

        self.logs = [{
            "node": n.name,
            "node_id": n.id,
            "operator_id": n.operator_id,
            "status": "skipped",
            "latency_ms": 0,
            "error": None,
        } for n in flow.nodes]

    async def execute(self):
        logger.info("===== 流程开始 =====")
        logger.info(f"Run ID: {self.run_id}")
        logger.info(f"Trace ID: {self.trace_id}")
        logger.info(f"入口节点: {self.flow.entry_node}")
        logger.info(f"输出节点: {self.flow.output_node}")
        logger.info(f"输入参数: {self.ctx.initial_inputs}")

        app = AppBuilder(self.flow, self.ctx, self.logs).build()
        await app.ainvoke({"current_node": self.flow.entry_node, "should_stop": False})

        result = ResultCollector.collect(
            self.run_id,
            self.trace_id,
            self.flow.output_node,
            self.ctx,
            self.logs,
        )

        logger.info("===== 流程结束 =====")
        logger.info(f"最终输出: {result['output']}")
        logger.info(f"执行成功: {result['success']}")

        for log in self.logs:
            logger.info(f"[节点] {log}")

        return result
