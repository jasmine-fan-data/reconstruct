# -*- coding: utf-8 -*-

from typing import Dict, Any
from loguru import logger

from ..common.context_manager import ContextManager
from ..common.constants import NodeStatus, ExecutionStatus
from ..common.utils import TimeUtils, PathUtils
from ..common.config_accessor import ConfigAccessor
from ..common.error_handler import ErrorHandler
from ...models.base import NodeExecutionLog, OperatorConfig
from ...models.schemas import OperatorExecuteResponseData, FlowNode
from .operator_runner import OperatorRunner
from .operator_cache import OperatorCacheManager
from .operator_sandbox import OperatorSandbox


class OperatorExecutor:
    """算子单独执行器"""

    def __init__(self, operator_config: OperatorConfig, trace_id: str = None):
        self.operator_config = operator_config
        self.trace_id = trace_id or TimeUtils.gen_trace_id()
        self.run_id = TimeUtils.gen_run_id()
        self.start_time = None
        self.end_time = None
        self.start_timestamp = None
        self.end_timestamp = None

        logger.info(f"OperatorExecutor初始化 - operator_code: {operator_config.operator_code}, trace_id: {self.trace_id}")

    @ErrorHandler.catch_operator_error
    async def execute(self, inputs: Dict[str, Any]) -> OperatorExecuteResponseData:
        """异步执行算子"""
        self.start_time = TimeUtils.get_formatted_time()
        self.start_timestamp = TimeUtils.get_timestamp()

        original_inputs = inputs.copy()
        node_logs = []

        try:
            # 1. 创建上下文管理器
            messages = inputs.get('messages', [])
            ctx = ContextManager(messages)

            # 2. 创建算子运行器
            runner = OperatorRunner(ctx, node_logs)

            # 3. 创建临时FlowNode
            temp_node = self._create_temp_flow_node(inputs)

            # 4. 异步获取算子目录
            cache_manager = OperatorCacheManager()
            operator_dir = await cache_manager.get_operator_path(
                operator_code=self.operator_config.operator_code,
                operator_version=self.operator_config.operator_version
            )

            if not operator_dir:
                raise RuntimeError(
                    f"无法找到或下载算子: {self.operator_config.operator_code}, "
                    f"版本: {self.operator_config.operator_version or 'default'}"
                )

            logger.info(f"算子路径获取成功: {operator_dir}")

            # 5. 创建节点日志条目
            node_log = self._create_node_log(temp_node)
            node_logs.append(node_log)

            # 6. 渲染输入
            resolved_inputs = ctx.render_value(temp_node.inputs)
            logger.info(f"渲染后的输入: {resolved_inputs}")
            node_log.inputs = resolved_inputs

            # 7. 异步加载算子
            operator_func = await runner.load_operator(temp_node)

            # 8. 异步执行算子
            result = await runner.run_operator(operator_func, resolved_inputs)

            # 9. 存储输出到上下文
            ctx.set_node_output(temp_node.id, result)

            # 10. 更新结束时间
            self.end_time = TimeUtils.get_formatted_time()
            self.end_timestamp = TimeUtils.get_timestamp()

            # 11. 更新日志状态为成功
            self._update_log_success(node_log, result)

            # 12. 构建响应
            response_data = self._build_success_response(result, original_inputs, node_logs)

            logger.info(
                f"算子执行完成 - operator_code: {self.operator_config.operator_code}, "
                f"版本: {self.operator_config.operator_version or 'default'}, "
                f"耗时: {node_log.latency_ms}ms"
            )

            return response_data

        except Exception as e:
            self.end_time = TimeUtils.get_formatted_time()
            self.end_timestamp = TimeUtils.get_timestamp()

            logger.error(f"算子执行失败: {e}")

            # 构建错误响应
            error_response = self._build_error_response(original_inputs, node_logs, str(e))

            if node_logs:
                self._update_log_failure(node_logs[-1], str(e))

            return error_response
        finally:
            # 清理算子沙箱缓存
            self._cleanup_sandbox()

    def _create_temp_flow_node(self, inputs: Dict[str, Any]) -> FlowNode:
        """创建临时FlowNode对象"""
        timestamp = int(TimeUtils.get_timestamp())

        return FlowNode(
            id=f"{self.operator_config.operator_code}_{timestamp}",
            operator_id=self.operator_config.operator_id or self.operator_config.operator_code,
            name=self.operator_config.operator_code,
            operator_code=self.operator_config.operator_code,
            operator_version=self.operator_config.operator_version,
            operators_type=self.operator_config.operator_code,
            published_path=self._build_published_path(),
            inputs=inputs
        )

    def _build_published_path(self) -> str:
        """构建发布路径"""
        if self.operator_config.published_path:
            return self.operator_config.published_path

        config_accessor = ConfigAccessor()
        operators_path = config_accessor.get_minio_value('operators_path', 'operators')

        zip_name = PathUtils.build_zip_name(self.operator_config.operator_code,
                                            self.operator_config.operator_version)

        return f"{operators_path}/{zip_name}"

    def _create_node_log(self, temp_node: FlowNode) -> NodeExecutionLog:
        """创建节点日志"""
        return NodeExecutionLog(
            node=temp_node.name,
            node_id=temp_node.id,
            operator_id=temp_node.operator_id,
            operator_code=self.operator_config.operator_code,
            operator_version=self.operator_config.operator_version or "default",
            operator_type=self.operator_config.operators_type_name or "direct",
            status=NodeStatus.SKIPPED,
            latency_ms=0,
            error=None,
            inputs=None,
            output=None,
            start_time=self.start_time,
            end_time=None
        )

    def _update_log_success(self, log: NodeExecutionLog, result: Dict[str, Any]):
        """更新日志为成功状态"""
        log.status = NodeStatus.SUCCESS
        log.end_time = self.end_time
        log.latency_ms = TimeUtils.calculate_latency_ms(self.start_timestamp, self.end_timestamp)
        log.output = result

    def _update_log_failure(self, log: NodeExecutionLog, error: str):
        """更新日志为失败状态"""
        log.status = NodeStatus.FAIL
        log.end_time = self.end_time
        log.error = error
        log.latency_ms = TimeUtils.calculate_latency_ms(self.start_timestamp, self.end_timestamp)

    def _build_success_response(self, result: Dict[str, Any], inputs: Dict[str, Any],
                                logs: list) -> OperatorExecuteResponseData:
        """构建成功响应"""
        return OperatorExecuteResponseData(
            run_id=self.run_id,
            trace_id=self.trace_id,
            status=ExecutionStatus.SUCCESS,
            start_time=self.start_time,
            end_time=self.end_time,
            latency_ms=TimeUtils.calculate_latency_ms(self.start_timestamp, self.end_timestamp),
            operator_code=self.operator_config.operator_code,
            operator_version=self.operator_config.operator_version or "default",
            operator_type=self.operator_config.operators_type_name,
            output=result,
            inputs=inputs,
            logs=[log.dict() for log in logs],
            error=None
        )

    def _build_error_response(self, inputs: Dict[str, Any], logs: list,
                              error: str) -> OperatorExecuteResponseData:
        """构建错误响应"""
        return OperatorExecuteResponseData(
            run_id=self.run_id,
            trace_id=self.trace_id,
            status=ExecutionStatus.FAIL,
            start_time=self.start_time,
            end_time=self.end_time,
            latency_ms=TimeUtils.calculate_latency_ms(self.start_timestamp, self.end_timestamp),
            operator_code=self.operator_config.operator_code,
            operator_version=self.operator_config.operator_version or "default",
            operator_type=self.operator_config.operators_type_name,
            output={},
            inputs=inputs,
            logs=[log.dict() for log in logs] if logs else [],
            error=error
        )

    def _cleanup_sandbox(self):
        """清理沙箱缓存"""
        try:
            OperatorSandbox.clear_cache()
            logger.debug("算子沙箱缓存已清理")
        except Exception as e:
            logger.debug(f"清理沙箱缓存失败: {e}")