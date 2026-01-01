# -*- coding: utf-8 -*-

from typing import Dict, Any
from loguru import logger

from ..common.context_manager import ContextManager
from ..common.constants import NodeStatus, ExecutionStatus
from ..common.utils import get_formatted_time, get_timestamp, calculate_latency_ms, build_zip_name
from ..common.config_manager import ConfigManager
from ...models.base import NodeExecutionLog, OperatorConfig
from ...models.schemas import OperatorExecuteResponseData
from ...models.schemas import FlowNode
from .operator_runner import OperatorRunner
from .operator_cache import OperatorCacheManager
from .operator_sandbox import OperatorSandbox


class OperatorExecutor:
    """算子单独执行器"""

    def __init__(self, operator_config: OperatorConfig, trace_id: str = None):
        self.operator_config = operator_config
        self.trace_id = trace_id or f"op-{int(get_timestamp() * 1000)}"
        self.run_id = f"run-{int(get_timestamp() * 1000)}"
        self.start_time = None
        self.end_time = None
        self.start_timestamp = None
        self.end_timestamp = None

        logger.info(f"OperatorExecutor初始化 - operator_code: {operator_config.operator_code}, trace_id: {self.trace_id}")

    async def execute(self, inputs: Dict[str, Any]) -> OperatorExecuteResponseData:
        """执行算子"""
        self.start_time = get_formatted_time()
        self.start_timestamp = get_timestamp()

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

            # 4. 获取算子目录
            cache_manager = OperatorCacheManager()
            operator_dir = cache_manager.get_operator_path(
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
            node_log = NodeExecutionLog(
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
            node_logs.append(node_log)

            # 6. 渲染输入
            resolved_inputs = ctx.render_value(temp_node.inputs)
            logger.info(f"渲染后的输入: {resolved_inputs}")
            node_log.inputs = resolved_inputs

            # 7. 加载算子
            operator_func = runner.load_operator(temp_node)

            # 8. 执行算子
            result = await runner.run_operator(operator_func, resolved_inputs)

            # 9. 存储输出到上下文
            ctx.set_node_output(temp_node.id, result)

            # 10. 更新结束时间
            self.end_time = get_formatted_time()
            self.end_timestamp = get_timestamp()

            # 11. 更新日志状态为成功
            node_log.status = NodeStatus.SUCCESS
            node_log.end_time = self.end_time
            node_log.latency_ms = calculate_latency_ms(self.start_timestamp, self.end_timestamp)
            node_log.output = result

            # 12. 构建响应
            response_data = OperatorExecuteResponseData(
                run_id=self.run_id,
                trace_id=self.trace_id,
                status=ExecutionStatus.SUCCESS,
                start_time=self.start_time,
                end_time=self.end_time,
                latency_ms=node_log.latency_ms,
                operator_code=self.operator_config.operator_code,
                operator_version=self.operator_config.operator_version or "default",
                operator_type=self.operator_config.operators_type_name,
                output=result,
                inputs=original_inputs,
                logs=[log.dict() for log in node_logs],
                error=None
            )

            logger.info(
                f"算子执行完成 - operator_code: {self.operator_config.operator_code}, "
                f"版本: {self.operator_config.operator_version or 'default'}, "
                f"耗时: {node_log.latency_ms}ms"
            )

            return response_data

        except Exception as e:
            self.end_time = get_formatted_time()
            self.end_timestamp = get_timestamp()

            logger.error(f"算子执行失败: {e}")

            # 构建错误响应
            error_response = OperatorExecuteResponseData(
                run_id=self.run_id,
                trace_id=self.trace_id,
                status=ExecutionStatus.FAIL,
                start_time=self.start_time,
                end_time=self.end_time,
                latency_ms=calculate_latency_ms(self.start_timestamp, self.end_timestamp),
                operator_code=self.operator_config.operator_code,
                operator_version=self.operator_config.operator_version or "default",
                operator_type=self.operator_config.operators_type_name,
                output={},
                inputs=original_inputs,
                logs=[log.dict() for log in node_logs] if node_logs else [],
                error=str(e)
            )

            if node_logs:
                node_logs[-1].status = NodeStatus.FAIL
                node_logs[-1].end_time = self.end_time
                node_logs[-1].error = str(e)
                node_logs[-1].latency_ms = calculate_latency_ms(self.start_timestamp, self.end_timestamp)

            return error_response
        finally:
            # 清理算子沙箱缓存
            try:
                OperatorSandbox.clear_cache()
                logger.debug("算子沙箱缓存已清理")
            except Exception as e:
                logger.debug(f"清理沙箱缓存失败: {e}")

    def _create_temp_flow_node(self, inputs: Dict[str, Any]) -> FlowNode:
        """创建临时FlowNode对象"""
        timestamp = int(get_timestamp())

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

        config = ConfigManager()
        operators_path = config.minio_config.get('operators_path', 'operators')

        zip_name = build_zip_name(self.operator_config.operator_code, self.operator_config.operator_version)

        return f"{operators_path}/{zip_name}"