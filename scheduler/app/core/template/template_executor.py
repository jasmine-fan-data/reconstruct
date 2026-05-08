# -*- coding: utf-8 -*-

from loguru import logger
import copy

from ..common.context_manager import ContextManager
from ..common.constants import NodeStatus, ExecutionStatus
from ..common.error_response import ErrorResponseBuilder
from ..utils.time_utils import TimeUtils, ExecutionTimer
from ...models.base import NodeExecutionLog
from .template_builder import TemplateBuilder
from .template_result_collector import TemplateResultCollector


class TemplateExecutor:
    def __init__(self, flow, messages, trace_id=None, template=None, operators=None, stream_callback=None):
        if hasattr(flow, 'dict'):
            self.original_flow_dict = flow.dict()
        else:
            self.original_flow_dict = flow

        self.original_flow = flow

        self.flow = copy.deepcopy(flow)

        # 使用ContextManager 构造函数
        self.ctx = ContextManager(messages, trace_id)
        self.run_id = TimeUtils.gen_run_id()
        self.trace_id = TimeUtils.gen_trace_id(trace_id)
        self.template = template
        self.operators = operators or []
        self.timer = ExecutionTimer()
        self.original_messages = messages

        # 追踪已经推送过流式事件的节点 ID，用于执行结束后补发跳过节点
        self._notified_node_ids: set = set()

        # 包装 stream_callback：每次推送时记录 node_id，避免后续重复推送
        if stream_callback:
            async def _tracking_callback(log_data: dict):
                node_id = log_data.get('node_id')
                # 仅"经典节点完成日志"才登记 node_id（用于补发跳过事件判定）
                # llm_chunk / llm_chunk_start / llm_chunk_end 等中间事件不应占位
                event_type = log_data.get('type')
                is_node_log = (event_type in (None, 'node_complete')) and ('status' in log_data)
                if node_id and is_node_log:
                    self._notified_node_ids.add(node_id)
                await stream_callback(log_data)

            self.stream_callback = _tracking_callback
        else:
            self.stream_callback = None

        # 设置上下文中的 trace_id
        self.ctx.set_trace_id(self.trace_id)

        self._process_internal_flow_structure()

        # 初始化每个节点的日志，默认状态为 SKIPPED
        self.logs = []
        for n in self.flow.nodes:
            operator_code = n.operator_code or n.operator_id or "unknown"
            operator_type = getattr(n, 'operators_type_name', None) or "unknown"
            operator_version = getattr(n, 'operator_version', None) or "default"
            operator_version_id = getattr(n, 'operator_version_id', None)
            operator_id = getattr(n, 'operator_id', None) or ""

            self.logs.append(NodeExecutionLog(
                node=n.name,
                node_id=n.id,
                operator_id=operator_id,
                operator_code=operator_code,
                operator_type=operator_type,
                operator_version=operator_version,
                operator_version_id=operator_version_id,
                status=NodeStatus.SKIPPED,
                latency_ms=0,
                error=None,
                inputs=None,
                output=None,
                start_time=None,
                end_time=None,
                is_final_output=False
            ))

        logger.info(f"TemplateExecutor初始化 - 传入trace_id: {trace_id}, 最终使用trace_id: {self.trace_id}")

    async def execute(self):
        """执行流程"""
        self.timer.start()

        try:
            # 检查是否有并行结构
            has_parallel = self._check_parallel_structure()

            if has_parallel:
                logger.info("检测到并行结构，使用并行执行模式")
                await self._run_graph_parallel()
            else:
                logger.info("没有并行结构，使用简单执行模式")
                await self._run_graph()

            # 流式模式下，补发所有尚未推送的 SKIPPED 节点事件
            await self._flush_skipped_stream_events()

            # 记录结束时间
            self.timer.end()

            # 判断整体执行状态
            execution_status = self._determine_execution_status()

            template_info = self._get_template_info_with_original_data()

            result = TemplateResultCollector.collect(
                self.run_id,
                self.trace_id,
                self.flow.output_nodes,
                self.ctx,
                self.logs,
                self.timer.start_time,
                self.timer.end_time,
                self.original_messages,
                execution_status,
                self.timer.get_latency_ms(),
                template_info
            )

            self._log_execution_summary(execution_status)

            return result

        except Exception as e:
            self.timer.end()

            logger.error(f"流程执行失败: {e}")
            execution_status = ExecutionStatus.FAIL

            template_info = self._get_template_info_with_original_data()
            error_response = ErrorResponseBuilder.create_execute_error(
                trace_id=self.trace_id,
                run_id=self.run_id,
                messages=self.original_messages,
                template=template_info.get("template") if template_info else None,
                flow_json=template_info.get("flow_json") if template_info else None,
                error_message=str(e)
            )

            result_dict = error_response.dict()
            result_dict["logs"] = [log.dict() if hasattr(log, 'dict') else log for log in self.logs]
            result_dict["start_time"] = self.timer.start_time
            result_dict["end_time"] = self.timer.end_time
            result_dict["latency_ms"] = self.timer.get_latency_ms()

            logger.error("===== 流程执行失败 =====")
            if self.template:
                template_name = self.template.get('name') if isinstance(self.template, dict) else getattr(self.template,
                                                                                                          'name',
                                                                                                          'Unknown')
                logger.error(f"模板: {template_name}")
            logger.error(f"错误信息: {e}")
            logger.error(f"开始时间: {self.timer.start_time}")
            logger.error(f"结束时间: {self.timer.end_time}")
            logger.error(f"总耗时: {self.timer.get_formatted_duration()}")
            logger.error(f"使用的Trace ID: {self.trace_id}")

            return result_dict

    async def _flush_skipped_stream_events(self):
        """
        流式执行结束后，为所有尚未推送过流式事件的节点补发一次事件。

        背景：
        - TemplateRunner.run() 对每个实际执行（含 skip_operator_ids 提前跳过）的节点
          都会触发 stream_callback，同时 _tracking_callback 会记录 node_id。
        - 流程路由未到达的节点（真正被跳过的）永远不会调用 runner.run()，
          因此其 stream_callback 从未被触发，客户端收不到这些节点的跳过状态。
        - 本方法在图执行结束后遍历 self.logs，将所有未推送的节点补发一次。
        """
        if not self.stream_callback:
            return

        for log in self.logs:
            node_id = log.node_id if hasattr(log, 'node_id') else log.get('node_id')
            if node_id and node_id not in self._notified_node_ids:
                try:
                    log_data = log.dict() if hasattr(log, 'dict') else log
                    logger.info(f"补发跳过节点流式事件: {log_data.get('node', node_id)} ({node_id})")
                    await self.stream_callback(log_data)
                except Exception as e:
                    logger.error(f"补发跳过节点流式事件失败: {node_id}, 错误: {e}")

    def _determine_execution_status(self):
        """确定整体执行状态"""
        has_fail = any(log.status == NodeStatus.FAIL for log in self.logs)
        has_risk = any(log.status == NodeStatus.RISK for log in self.logs)

        if has_fail:
            return ExecutionStatus.FAIL
        elif has_risk:
            return ExecutionStatus.RISK
        else:
            return ExecutionStatus.SUCCESS

    def _check_parallel_structure(self):
        """检查流程是否有并行结构"""
        # 检查是否有节点有多个出边
        for node in self.flow.nodes:
            outgoing_edges = [e for e in self.flow.edges if e.source == node.id]
            if len(outgoing_edges) > 1:
                logger.info(f"节点 {node.id} 有 {len(outgoing_edges)} 个出边，检测到并行结构")
                return True

        # 检查是否有节点有多个入边（汇聚点）
        for node in self.flow.nodes:
            incoming_edges = [e for e in self.flow.edges if e.target == node.id]
            if len(incoming_edges) > 1:
                logger.info(f"节点 {node.id} 有 {len(incoming_edges)} 个入边，检测到汇聚结构")
                return True

        return False

    def _process_internal_flow_structure(self):
        """处理流程结构，确保entry_node和output_nodes格式正确"""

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

        logger.info(f"处理后的entry_node: {self.flow.entry_node}")
        logger.info(f"处理后的output_nodes: {self.flow.output_nodes}")
        logger.info(f"TemplateExecutor初始化 - 使用的trace_id: {self.trace_id}")

    def _get_template_info_with_original_data(self):
        """获取模板信息"""
        template_info = {
            "flow_json": self.original_flow_dict
        }

        if self.template:
            if hasattr(self.template, 'dict'):
                template_info["template"] = self.template.dict()
            else:
                template_info["template"] = self.template

        return template_info

    def _log_execution_summary(self, execution_status):
        """记录执行摘要"""
        logger.info("===== 流程结束 =====")
        if self.template:
            template_name = self.template.get('name') if isinstance(self.template, dict) else getattr(self.template,
                                                                                                      'name',
                                                                                                      'Unknown')
            logger.info(f"模板: {template_name}")
        logger.info(f"执行状态: {execution_status}")
        logger.info(f"开始时间: {self.timer.start_time}")
        logger.info(f"结束时间: {self.timer.end_time}")
        logger.info(f"总耗时: {self.timer.get_formatted_duration()}")
        logger.info(f"使用的Trace ID: {self.trace_id}")

        success_count = sum(1 for log in self.logs if log.status == NodeStatus.SUCCESS)
        fail_count = sum(1 for log in self.logs if log.status == NodeStatus.FAIL)
        risk_count = sum(1 for log in self.logs if log.status == NodeStatus.RISK)
        skipped_count = sum(1 for log in self.logs if log.status == NodeStatus.SKIPPED)

        logger.info(
            f"节点统计 - 总数: {len(self.logs)}, 成功: {success_count}, 有风险: {risk_count}, 失败: {fail_count}, 跳过: {skipped_count}")

    async def _run_graph(self):
        """内部通用的流程执行入口（顺序执行）"""
        logger.info("===== 流程开始（顺序执行） =====")
        logger.info(f"Run ID: {self.run_id}")
        logger.info(f"Trace ID: {self.trace_id}")
        if self.template:
            logger.info(
                f"模板: {self.template.get('name') if isinstance(self.template, dict) else getattr(self.template, 'name', 'Unknown')}")
        logger.info(f"入口节点: {self.flow.entry_node}")
        logger.info(f"输出节点: {self.flow.output_nodes}")
        logger.info(f"输入消息: {self.original_messages}")

        self.ctx.set_execution_context('executor', self)

        app = TemplateBuilder(self.flow, self.ctx, self.logs, self.stream_callback).build_simple()

        await app.ainvoke(
            {
                "current_node": self.flow.entry_node[0],
                "should_stop": False,
            }
        )

    async def _run_graph_parallel(self):
        """并行执行流程"""
        logger.info("===== 流程开始（并行执行） =====")
        logger.info(f"Run ID: {self.run_id}")
        logger.info(f"Trace ID: {self.trace_id}")
        if self.template:
            logger.info(
                f"模板: {self.template.get('name') if isinstance(self.template, dict) else getattr(self.template, 'name', 'Unknown')}")
        logger.info(f"入口节点: {self.flow.entry_node}")
        logger.info(f"输出节点: {self.flow.output_nodes}")
        logger.info(f"输入消息: {self.original_messages}")

        self.ctx.set_execution_context('executor', self)

        app = TemplateBuilder(self.flow, self.ctx, self.logs, self.stream_callback).build()

        await app.ainvoke(
            {
                "active_nodes": self.flow.entry_node,
                "pending_nodes": [],
                "completed_nodes": [],
                "should_stop": False,
                "node_results": {},
            }
        )