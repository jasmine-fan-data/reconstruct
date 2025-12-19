from loguru import logger
from datetime import datetime
import time

from .state import gen_run_id, gen_trace_id
from .app_builder import AppBuilder
from .result_collector import ResultCollector
from ...core.context_manager import ContextManager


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

        # 处理entry_node和output_nodes的不同格式
        self._process_flow_structure()

        # 初始化每个节点的日志
        self.logs = []
        for n in flow.nodes:
            operator_code = n.operator_code or n.operator_id or "unknown"
            self.logs.append({
                "node": n.name,
                "node_id": n.id,
                "operator_id": n.operator_id,
                "operator_code": operator_code,
                "operator_type": "unknown",
                "status": "pending",
                "latency_ms": 0,
                "error": None,
                "inputs": None,
                "output": None,
                "start_time": None,
                "end_time": None
            })

        logger.info(f"FlowExecutor初始化 - 传入trace_id: {trace_id}, 最终使用trace_id: {self.trace_id}")

    def _process_flow_structure(self):
        """处理流程结构，确保entry_node和output_nodes格式正确"""
        # 处理entry_node
        processed_entry_nodes = []
        for entry in self.flow.entry_node:
            if isinstance(entry, dict) and 'node_id' in entry:
                processed_entry_nodes.append(entry['node_id'])
            elif isinstance(entry, str):
                processed_entry_nodes.append(entry)
            elif hasattr(entry, 'node_id'):
                processed_entry_nodes.append(entry.node_id)
            else:
                logger.warning(f"无法处理的entry_node格式: {entry}")
        self.flow.entry_node = processed_entry_nodes

        # 处理output_nodes
        processed_output_nodes = []
        for output in self.flow.output_nodes:
            if isinstance(output, dict) and 'node_id' in output:
                processed_output_nodes.append(output['node_id'])
            elif isinstance(output, str):
                processed_output_nodes.append(output)
            elif hasattr(output, 'node_id'):
                processed_output_nodes.append(output.node_id)
            else:
                logger.warning(f"无法处理的output_nodes格式: {output}")
        self.flow.output_nodes = processed_output_nodes

        logger.info(f"处理后entry_node: {self.flow.entry_node}")
        logger.info(f"处理后output_nodes: {self.flow.output_nodes}")

        logger.info(f"FlowExecutor初始化 - 使用的trace_id: {self.trace_id}")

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
                "output_nodes": self.flow.output_nodes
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
        logger.info(f"输出节点: {self.flow.output_nodes}")
        logger.info(f"输入参数: {self.ctx.initial_inputs}")

        app = AppBuilder(self.flow, self.ctx, self.logs).build()

        await app.ainvoke(
            {
                "current_node": self.flow.entry_node[0],  # 取第一个入口节点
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

            # 收集所有输出节点的结果
            all_outputs = {}
            for output_node_id in self.flow.output_nodes:
                node_output = self.ctx.get_node_output(output_node_id)
                if node_output:
                    all_outputs[output_node_id] = node_output

            # 记录结束时间
            self.end_time = self._get_formatted_time()
            self.end_timestamp = time.time()

            # 计算总耗时（毫秒）
            total_duration_ms = self._calculate_total_duration_ms()

            # 判断整体执行状态
            execution_status = "success" if all(l["status"] != "fail" for l in self.logs) else "fail"

            # 获取模板信息
            template_info = self._get_template_info()

            # 收集结果
            result = ResultCollector.collect(
                self.run_id,
                self.trace_id,
                self.flow.output_nodes,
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

            # 获取模板信息
            template_info = self._get_template_info()

            result = ResultCollector.collect(
                self.run_id,
                self.trace_id,
                self.flow.output_nodes,
                self.ctx,
                self.logs,
                self.start_time,
                self.end_time,
                self.original_input,
                execution_status,
                total_duration_ms,
                template_info
            )

            # 如果输出为空，提供一个默认的错误输出结构
            if not result["output"] or result["output"] == {}:
                default_output = {
                    "data": {
                        "content": f"流程执行失败: {str(e)}",
                        "status": "error",
                        "details": {
                            "error_message": str(e),
                            "trace_id": self.trace_id,
                            "run_id": self.run_id
                        }
                    }
                }

                # 更新结果中的输出
                result["output"] = default_output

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

    def _find_streaming_nodes(self):
        """
        查找需要流式执行的节点。
        查找规则：
        1. 检查节点的llm_service.stream配置
        2. 检查全局inputs中的stream配置
        3. 如果没有找到，返回空列表
        """
        streaming_nodes = []

        for node in self.flow.nodes:
            try:
                # 从节点配置中查找流式配置
                node_inputs = node.inputs or {}
                llm_cfg = node_inputs.get("llm_service")

                if isinstance(llm_cfg, dict) and llm_cfg.get("stream") in [True, "true", "True", "1", 1]:
                    streaming_nodes.append(node.id)
                    continue

                # 从全局输入中查找对应节点的流式配置
                node_name_in_inputs = node.name.replace(" ", "_").lower()
                if node_name_in_inputs in self.original_input:
                    node_global_cfg = self.original_input[node_name_in_inputs]
                    if isinstance(node_global_cfg, dict):
                        global_llm_cfg = node_global_cfg.get("llm_service")
                        if isinstance(global_llm_cfg, dict) and global_llm_cfg.get("stream") in [True, "true", "True",
                                                                                                 "1", 1]:
                            streaming_nodes.append(node.id)
                            continue

            except Exception as e:
                logger.warning(f"检查节点 {node.id} 流式配置时出错: {e}")
                continue

        logger.info(f"找到的流式节点: {streaming_nodes}")
        return streaming_nodes

    async def prepare_for_streaming_answer(self):
        """为流式输出准备上下文。"""
        self.start_time = self._get_formatted_time()
        self.start_timestamp = time.time()

        try:
            # 查找所有配置了流式执行的节点
            streaming_node_ids = self._find_streaming_nodes()

            if not streaming_node_ids:
                logger.warning("未找到任何配置了流式执行的节点")
                return None, None

            # 将流式节点标记为跳过
            skip_operator_ids = set()
            for node in self.flow.nodes:
                if node.id in streaming_node_ids:
                    skip_operator_ids.add(node.operator_id)

            self.ctx.skip_operator_ids = skip_operator_ids

            logger.info(f"流式预执行：跳过的算子ID: {skip_operator_ids}")
            if self.template:
                template_name = self.template.get('name') if isinstance(self.template, dict) else getattr(self.template,
                                                                                                          'name',
                                                                                                          'Unknown')
                logger.info(f"模板: {template_name}")
            await self._run_graph()

            # 记录结束时间
            self.end_time = self._get_formatted_time()
            self.end_timestamp = time.time()

            # 计算总耗时（毫秒）
            total_duration_ms = self._calculate_total_duration_ms()
            logger.info(f"流式预执行总耗时: {total_duration_ms}ms")
            logger.info(f"使用的Trace ID: {self.trace_id}")

            # 从跳过的节点中选择第一个作为流式执行节点
            agg_node = None
            for node in self.flow.nodes:
                if node.operator_id in skip_operator_ids:
                    agg_node = node
                    break

            if not agg_node:
                logger.warning("未找到流式执行节点")
                return None, None

            # 渲染出真实入参 - 完全依赖配置中的变量渲染
            resolved_inputs = self.ctx.render_value(agg_node.inputs)

            logger.info(f"流式模式命中的节点: {agg_node.name} ({agg_node.id})")
            logger.info(f"流式模式下节点实际入参: {resolved_inputs}")

            return agg_node, resolved_inputs

        except Exception as e:
            self.end_time = self._get_formatted_time()
            self.end_timestamp = time.time()
            total_duration_ms = self._calculate_total_duration_ms()

            logger.error(f"流式预执行失败: {e}")
            if self.template:
                template_name = self.template.get('name') if isinstance(self.template, dict) else getattr(self.template,
                                                                                                          'name',
                                                                                                          'Unknown')
                logger.error(f"模板: {template_name}")
            logger.error(f"流式预执行总耗时: {total_duration_ms}ms")
            logger.error(f"使用的Trace ID: {self.trace_id}")

            return None, None