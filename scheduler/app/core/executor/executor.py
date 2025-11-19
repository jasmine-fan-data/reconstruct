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

    async def _run_graph(self):
        """
        内部通用的流程执行入口。

        注意：是否跳过部分算子由 ContextManager 上的
        ctx.skip_operator_ids 控制，具体逻辑在 NodeRunner 中实现。
        """
        logger.info("===== 流程开始 =====")
        logger.info(f"Run ID: {self.run_id}")
        logger.info(f"Trace ID: {self.trace_id}")
        logger.info(f"入口节点: {self.flow.entry_node}")
        logger.info(f"输出节点（配置）: {self.flow.output_node}")
        logger.info(f"输入参数: {self.ctx.initial_inputs}")

        app = AppBuilder(self.flow, self.ctx, self.logs).build()

        # 这里我们不依赖 state，只是把流程完整跑完
        await app.ainvoke(
            {
                "current_node": self.flow.entry_node,
                "should_stop": False,
            }
        )

    async def execute(self):
        """
        默认非流式执行：完整跑完所有节点，并收集最终输出。
        """
        # 确保普通执行模式下不跳过任何算子
        if hasattr(self.ctx, "skip_operator_ids"):
            delattr(self.ctx, "skip_operator_ids")

        await self._run_graph()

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

    async def prepare_for_streaming_answer(self):
        """
        为答案聚合流式输出准备上下文：

        - 跑完前置节点，但跳过答案聚合算子（operator_id=7）的实际执行；
        - 根据路由日志推断本次命中的答案聚合节点（open_domain / faq_answer / hybrid_answer 中的一个）；
        - 返回该节点对象和渲染后的真实入参 dict。
        """
        # 标记需要跳过的算子 ID，让 NodeRunner 只占位不真正执行
        self.ctx.skip_operator_ids = {7}

        logger.info("===== 流式预执行：跳过答案聚合算子，先跑完前置节点 =====")
        await self._run_graph()

        # 推断本次真正命中的答案聚合节点
        agg_node_id = None
        for log in self.logs:
            if log.get("operator_id") == 7 and log.get("status") == "success":
                agg_node_id = log.get("node_id")

        if not agg_node_id:
            logger.warning("本次流程未命中任何答案聚合节点，可能提前结束或配置异常。")
            return None, None

        # 拿到节点定义
        agg_node = next((n for n in self.flow.nodes if n.id == agg_node_id), None)
        if not agg_node:
            logger.warning(f"未在 flow.nodes 中找到答案聚合节点定义: {agg_node_id}")
            return None, None

        # 渲染出真实入参
        resolved_inputs = self.ctx.render_value(agg_node.inputs)

        logger.info(f"流式模式命中的答案聚合节点: {agg_node.name} ({agg_node.id})")
        logger.info(f"流式模式下聚合节点实际入参: {resolved_inputs}")

        return agg_node, resolved_inputs
