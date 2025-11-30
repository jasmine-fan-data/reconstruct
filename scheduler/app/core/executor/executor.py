from loguru import logger
from datetime import datetime
import time

from .state import gen_run_id, gen_trace_id
from .app_builder import AppBuilder
from .result_collector import ResultCollector
from ...core.context_manager import ContextManager
from ...core.operator_loader import get_skip_operator_ids_by_types, get_current_registry


class FlowExecutor:
    def __init__(self, flow, inputs, trace_id=None, template=None, operators=None):
        self.flow = flow
        self.ctx = ContextManager(inputs)
        self.run_id = gen_run_id()
        self.trace_id = gen_trace_id(trace_id)
        self.template = template
        self.operators = operators or []
        self.start_time = None
        self.end_time = None
        self.start_timestamp = None
        self.end_timestamp = None
        self.original_input = inputs

        # 初始化每个节点的日志，预留输入 / 输出字段
        self.logs = [
            {
                "node": n.name,
                "node_id": n.id,
                "operator_id": n.operator_id,
                "operator_type": self._get_operator_type(n.operator_id),
                "status": "skipped",
                "latency_ms": 0,
                "error": None,
                "inputs": None,
                "output": None,
                "start_time": None,
                "end_time": None
            }
            for n in flow.nodes
        ]

        logger.info(f"FlowExecutor初始化 - 传入trace_id: {trace_id}, 最终使用trace_id: {self.trace_id}")
        logger.info(f"包含 {len(self.operators)} 个算子配置")

    def _get_operator_type(self, operator_id: str) -> str:
        """根据算子ID获取算子类型"""
        registry = get_current_registry()
        if registry:
            operator_type = registry.get_operator_type_by_id(operator_id)
            return operator_type or "unknown"
        return "unknown"

    def _get_formatted_time(self):
        """获取格式化的时间字符串，格式：YYYY-MM-DD HH:MM:SS"""
        return datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    def _calculate_total_duration_ms(self):
        """计算总耗时（毫秒）"""
        if self.start_timestamp and self.end_timestamp:
            return int((self.end_timestamp - self.start_timestamp) * 1000)
        return 0

    def _get_template_info(self):
        """获取模板信息"""
        template_info = {
            "flow_json": self.flow.dict() if hasattr(self.flow, 'dict') else {
                "nodes": [node.dict() for node in self.flow.nodes] if hasattr(self.flow.nodes[0],
                                                                              'dict') else self.flow.nodes,
                "edges": [edge.dict() for edge in self.flow.edges] if hasattr(self.flow.edges[0],
                                                                              'dict') else self.flow.edges,
                "entry_node": self.flow.entry_node,
                "output_node": self.flow.output_node
            }
        }

        # 添加完整的模板信息
        if self.template:
            if hasattr(self.template, 'dict'):
                template_info["template"] = self.template.dict()
            else:
                template_info["template"] = self.template

        return template_info

    async def _run_graph(self):
        """内部通用的流程执行入口。"""

        logger.info("===== 流程开始 =====")
        logger.info(f"Run ID: {self.run_id}")
        logger.info(f"Trace ID: {self.trace_id}")
        if self.template:
            logger.info(
                f"模板: {self.template.get('name') if isinstance(self.template, dict) else getattr(self.template, 'name', 'Unknown')}")
        logger.info(f"入口节点: {self.flow.entry_node}")
        logger.info(f"输出节点: {self.flow.output_node}")
        logger.info(f"输入参数: {self.ctx.initial_inputs}")

        app = AppBuilder(self.flow, self.ctx, self.logs).build()

        await app.ainvoke(
            {
                "current_node": self.flow.entry_node,
                "should_stop": False,
            }
        )

    async def execute(self):
        """默认非流式执行：完整跑完所有节点，并收集最终输出。"""

        self.start_time = self._get_formatted_time()
        self.start_timestamp = time.time()

        try:
            if hasattr(self.ctx, "skip_operator_ids"):
                delattr(self.ctx, "skip_operator_ids")

            await self._run_graph()

            # === 根据 logs 推断最后一个真正执行成功的节点 ===
            last_success_node_id = None
            for log in self.logs:
                if log.get("status") == "success" and log.get("latency_ms", 0) > 0:
                    last_success_node_id = log.get("node_id")

            # 如果没有任何成功节点，就回退到 flow.output_node
            output_node_id = last_success_node_id or self.flow.output_node

            logger.info(f"最终输出节点（实际）: {output_node_id}")

            # 记录结束时间
            self.end_time = self._get_formatted_time()
            self.end_timestamp = time.time()

            # 计算总耗时（毫秒）
            total_duration_ms = self._calculate_total_duration_ms()

            # 判断整体执行状态
            execution_status = "success" if all(l["status"] != "fail" for l in self.logs) else "fail"

            # 获取模板信息
            template_info = self._get_template_info()

            # 使用推断出来的节点 ID 收集最终输出
            result = ResultCollector.collect(
                self.run_id,
                self.trace_id,
                output_node_id,
                self.ctx,
                self.logs,
                self.start_time,
                self.end_time,
                self.original_input,
                execution_status,
                total_duration_ms,
                template_info
            )

            logger.info("===== 流程结束 =====")
            if self.template:
                template_name = self.template.get('name') if isinstance(self.template, dict) else getattr(self.template,
                                                                                                          'name',
                                                                                                          'Unknown')
                logger.info(f"模板: {template_name}")
            logger.info(f"最终输出: {result['output']}")
            logger.info(f"执行状态: {execution_status}")
            logger.info(f"开始时间: {self.start_time}")
            logger.info(f"结束时间: {self.end_time}")
            logger.info(f"总耗时: {total_duration_ms}ms")
            logger.info(f"使用的Trace ID: {self.trace_id}")

            for log in self.logs:
                logger.info(f"[节点日志] {log}")

            return result

        except Exception as e:
            # 记录错误结束时间
            self.end_time = self._get_formatted_time()
            self.end_timestamp = time.time()
            total_duration_ms = self._calculate_total_duration_ms()

            logger.error(f"流程执行失败: {e}")

            # 构建错误结果
            execution_status = "error"

            # 尝试获取最后一个有输出的节点作为输出节点
            output_node_id = self.flow.output_node
            for log in reversed(self.logs):
                if log.get("output") is not None:
                    output_node_id = log.get("node_id")
                    break

            # 获取模板信息
            template_info = self._get_template_info()

            result = ResultCollector.collect(
                self.run_id,
                self.trace_id,
                output_node_id,
                self.ctx,
                self.logs,
                self.start_time,
                self.end_time,
                self.original_input,
                execution_status,
                total_duration_ms,
                template_info
            )

            logger.error("===== 流程执行失败 =====")
            if self.template:
                template_name = self.template.get('name') if isinstance(self.template, dict) else getattr(self.template,
                                                                                                          'name',
                                                                                                          'Unknown')
                logger.error(f"模板: {template_name}")
            logger.error(f"错误信息: {e}")
            logger.error(f"开始时间: {self.start_time}")
            logger.error(f"结束时间: {self.end_time}")
            logger.error(f"总耗时: {total_duration_ms}ms")
            logger.error(f"使用的Trace ID: {self.trace_id}")

            return result


    async def prepare_for_streaming_answer(self):
        """为答案聚合流式输出准备上下文。"""

        self.start_time = self._get_formatted_time()
        self.start_timestamp = time.time()

        try:
            # 使用算子类型来标记需要跳过的算子
            skip_operator_types = {"answer_aggregator"}
            skip_operator_ids = get_skip_operator_ids_by_types(skip_operator_types)

            self.ctx.skip_operator_ids = skip_operator_ids

            logger.info(f"流式预执行：跳过的算子类型: {skip_operator_types}, 对应的算子ID: {skip_operator_ids}")
            if self.template:
                template_name = self.template.get('name') if isinstance(self.template, dict) else getattr(self.template,
                                                                                                          'name', 'Unknown')
                logger.info(f"模板: {template_name}")
            await self._run_graph()

            # 记录结束时间
            self.end_time = self._get_formatted_time()
            self.end_timestamp = time.time()

            # 计算总耗时（毫秒）
            total_duration_ms = self._calculate_total_duration_ms()
            logger.info(f"流式预执行总耗时: {total_duration_ms}ms")
            logger.info(f"使用的Trace ID: {self.trace_id}")

            # 推断本次真正命中的答案聚合节点（通过算子类型）
            agg_node_id = None
            for log in self.logs:
                operator_type = self._get_operator_type(log.get("operator_id", ""))
                if operator_type == "answer_aggregator" and log.get("status") == "success":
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

            # 确保所有必要字段都存在
            if "messages" not in resolved_inputs:
                resolved_inputs["messages"] = self.ctx.initial_inputs.get("messages", [])

            # 尝试从查询重写节点获取 rewritten_query 和 expanded_queries
            rewritten_query = ""
            expanded_queries = []

            # 查找查询重写节点的输出
            for node in self.flow.nodes:
                if hasattr(node, 'operator_id'):
                    operator_type = self._get_operator_type(node.operator_id)
                    if operator_type == "query_rewriter":
                        node_output = self.ctx.get_node_output(node.id)
                        if node_output and isinstance(node_output, dict) and "data" in node_output:
                            rewritten_data = node_output["data"]
                            if isinstance(rewritten_data, dict):
                                rewritten_query = rewritten_data.get("rewritten_query", "")
                                expanded_queries = rewritten_data.get("expanded_queries", [])
                                break

            # 设置到输入参数中
            if "rewritten_query" not in resolved_inputs:
                resolved_inputs["rewritten_query"] = rewritten_query
            if "expanded_queries" not in resolved_inputs:
                resolved_inputs["expanded_queries"] = expanded_queries

            logger.info(f"流式模式命中的答案聚合节点: {agg_node.name} ({agg_node.id})")
            logger.info(f"流式模式下聚合节点实际入参: {resolved_inputs}")

            return agg_node, resolved_inputs

        except Exception as e:
            # 记录错误结束时间
            self.end_time = self._get_formatted_time()
            self.end_timestamp = time.time()
            total_duration_ms = self._calculate_total_duration_ms()

            logger.error(f"流式预执行失败: {e}")
            if self.template:
                template_name = self.template.get('name') if isinstance(self.template, dict) else getattr(self.template,
                                                                                                          'name', 'Unknown')
                logger.error(f"模板: {template_name}")
            logger.error(f"流式预执行总耗时: {total_duration_ms}ms")
            logger.error(f"使用的Trace ID: {self.trace_id}")

            return None, None