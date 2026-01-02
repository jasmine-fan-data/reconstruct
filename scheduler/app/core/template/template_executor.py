# -*- coding: utf-8 -*-

from loguru import logger

from ..common.context_manager import ContextManager
from ..common.constants import NodeStatus, ExecutionStatus
from ..common.utils import TimeUtils, ExecutionTimer
from ...models.base import NodeExecutionLog
from .template_builder import TemplateBuilder
from .template_result_collector import TemplateResultCollector
from ..operator.operator_sandbox import OperatorSandbox


class TemplateExecutor:
    def __init__(self, flow, messages, trace_id=None, template=None, operators=None):
        self.flow = flow
        self.ctx = ContextManager(messages)
        self.run_id = TimeUtils.gen_run_id()
        self.trace_id = TimeUtils.gen_trace_id(trace_id)
        self.template = template
        self.operators = operators or []
        self.timer = ExecutionTimer()
        self.original_messages = messages

        # 处理entry_node和output_nodes的不同格式
        self._process_flow_structure()

        # 初始化每个节点的日志
        self.logs = []
        for n in flow.nodes:
            operator_code = n.operator_code or n.operator_id or "unknown"
            operator_type = getattr(n, 'operators_type_name', None) or "unknown"
            operator_version = getattr(n, 'operator_version', None) or "default"

            self.logs.append(NodeExecutionLog(
                node=n.name,
                node_id=n.id,
                operator_id=n.operator_id,
                operator_code=operator_code,
                operator_type=operator_type,
                operator_version=operator_version,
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
            # 运行流程
            await self._run_graph()

            # 记录结束时间
            self.timer.end()

            # 判断整体执行状态
            execution_status = ExecutionStatus.SUCCESS if all(
                l.status != NodeStatus.FAIL for l in self.logs) else ExecutionStatus.FAIL

            # 获取模板信息
            template_info = self._get_template_info()

            # 收集结果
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

            template_info = self._get_template_info()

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

            # 如果输出为空，提供一个默认的错误输出结构
            if not result["output"] or result["output"] == {}:
                default_output = {
                    "data": {
                        "content": f"流程执行失败: {str(e)}",
                        "status": "fail",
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
            logger.error(f"开始时间: {self.timer.start_time}")
            logger.error(f"结束时间: {self.timer.end_time}")
            logger.error(f"总耗时: {self.timer.get_formatted_duration()}")
            logger.error(f"使用的Trace ID: {self.trace_id}")

            return result
        finally:
            # 清理算子沙箱缓存
            try:
                OperatorSandbox.clear_cache()
                logger.debug("流程执行完成，算子沙箱缓存已清理")
            except Exception as e:
                logger.debug(f"清理沙箱缓存失败: {e}")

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
        logger.info(f"TemplateExecutor初始化 - 使用的trace_id: {self.trace_id}")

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
        skipped_count = sum(1 for log in self.logs if log.status == NodeStatus.SKIPPED)

        logger.info(f"节点统计 - 总数: {len(self.logs)}, 成功: {success_count}, 失败: {fail_count}, 跳过: {skipped_count}")

    async def _run_graph(self):
        """内部通用的流程执行入口"""
        logger.info("===== 流程开始 =====")
        logger.info(f"Run ID: {self.run_id}")
        logger.info(f"Trace ID: {self.trace_id}")
        if self.template:
            logger.info(
                f"模板: {self.template.get('name') if isinstance(self.template, dict) else getattr(self.template, 'name', 'Unknown')}")
        logger.info(f"入口节点: {self.flow.entry_node}")
        logger.info(f"输出节点: {self.flow.output_nodes}")
        logger.info(f"输入消息: {self.original_messages}")

        app = TemplateBuilder(self.flow, self.ctx, self.logs).build()

        await app.ainvoke(
            {
                "current_node": self.flow.entry_node[0],
                "should_stop": False,
            }
        )