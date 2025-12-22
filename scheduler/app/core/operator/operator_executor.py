# -*- coding: utf-8 -*-

import time
from datetime import datetime
from typing import Dict, Any
from loguru import logger

from ..common.context_manager import ContextManager
from ...models.flow_schema import FlowNode
from .operator_runner import OperatorRunner
from .operator_cache import OperatorCacheManager


class OperatorExecutor:
    """算子单独执行器"""

    def __init__(self, operator_code: str, trace_id: str = None, operator_config: Dict[str, Any] = None):
        self.operator_code = operator_code
        self.trace_id = trace_id or f"op-{int(time.time() * 1000)}"
        self.run_id = f"run-{int(time.time() * 1000)}"
        self.operator_config = operator_config or {}
        self.operator_type = self.operator_config.get('operators_type_name')
        self.start_time = None
        self.end_time = None
        self.start_timestamp = None
        self.end_timestamp = None

        logger.info(f"OperatorExecutor初始化 - operator_code: {operator_code}, trace_id: {self.trace_id}")

    def _get_formatted_time(self):
        """获取格式化的时间字符串"""
        return datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    async def execute(self, inputs: Dict[str, Any]):
        """执行算子 - 与模板执行保持一致的模式"""
        self.start_time = self._get_formatted_time()
        self.start_timestamp = time.time()

        original_inputs = inputs.copy()

        try:
            # 1. 创建上下文管理器
            messages = inputs.get('messages', [])
            ctx = ContextManager(messages)

            # 2. 创建节点日志
            node_logs = []

            # 3. 创建算子运行器
            runner = OperatorRunner(ctx, node_logs)

            # 4. 创建临时FlowNode
            temp_node = self._create_temp_flow_node(inputs)

            # 5. 查找算子信息
            published_path = self.operator_config.get('published_path') or f"operators/{self.operator_code}.zip"

            # 6. 初始化算子缓存管理器
            cache_manager = OperatorCacheManager()
            operator_dir = cache_manager.get_operator_path_by_code(
                operator_code=self.operator_code,
                node_published_path=published_path
            )

            if not operator_dir:
                raise RuntimeError(f"无法找到或下载算子: {self.operator_code}, 发布路径: {published_path}")

            logger.info(f"算子路径获取成功: {operator_dir}")

            # 7. 创建节点日志条目
            node_log = {
                "node": temp_node.name,
                "node_id": temp_node.id,
                "operator_id": temp_node.operator_id,
                "operator_code": self.operator_code,
                "operator_type": self.operator_config.get('operators_type_name', 'direct'),
                "status": "skipped",
                "latency_ms": 0,
                "error": None,
                "inputs": None,
                "output": None,
                "start_time": self.start_time,
                "end_time": None
            }
            node_logs.append(node_log)

            # 8. 渲染输入
            resolved_inputs = ctx.render_value(temp_node.inputs)
            logger.info(f"渲染后的输入: {resolved_inputs}")
            node_log["inputs"] = resolved_inputs

            # 9. 加载算子
            operator_func = runner.load_operator(temp_node)

            # 10. 执行算子
            result = await runner.run_operator(operator_func, resolved_inputs)

            # 11. 存储输出到上下文
            ctx.set_node_output(temp_node.id, result)

            # 12. 更新结束时间
            self.end_time = self._get_formatted_time()
            self.end_timestamp = time.time()

            # 13. 更新日志状态为成功
            node_log["status"] = "success"
            node_log["end_time"] = self.end_time
            node_log["latency_ms"] = int((self.end_timestamp - self.start_timestamp) * 1000)
            node_log["output"] = result

            # 14. 构建响应
            response_data = {
                "run_id": self.run_id,
                "trace_id": self.trace_id,
                "status": "success",
                "start_time": self.start_time,
                "end_time": self.end_time,
                "latency_ms": node_log["latency_ms"],
                "operator_code": self.operator_code,
                "operator_type": self.operator_type,
                "output": result,
                "inputs": original_inputs,
                "logs": node_logs
            }

            logger.info(f"算子执行完成 - operator_code: {self.operator_code}, 耗时: {node_log['latency_ms']}ms")

            return response_data

        except Exception as e:
            self.end_time = self._get_formatted_time()
            self.end_timestamp = time.time()

            logger.error(f"算子执行失败: {e}")

            # 构建错误响应
            error_response = {
                "run_id": self.run_id,
                "trace_id": self.trace_id,
                "status": "error",
                "start_time": self.start_time,
                "end_time": self.end_time,
                "latency_ms": int((self.end_timestamp - self.start_timestamp) * 1000),
                "operator_code": self.operator_code,
                "operator_type": self.operator_type,
                "output": {
                    "error": str(e),
                    "message": "operator_execution_failed"
                },
                "inputs": original_inputs,
                "logs": node_logs if 'node_logs' in locals() else []
            }

            if 'node_log' in locals():
                node_log["status"] = "fail"
                node_log["end_time"] = self.end_time
                node_log["error"] = str(e)

            return error_response

    def _create_temp_flow_node(self, inputs: Dict[str, Any]) -> FlowNode:
        """创建临时FlowNode对象，模拟模板中的节点配置"""
        timestamp = int(time.time())

        operator_id = self.operator_config.get('operator_id', self.operator_code)
        published_path = self.operator_config.get('published_path', f"operators/{self.operator_code}.zip")

        return FlowNode(
            id=f"direct_{self.operator_code}_{timestamp}",
            operator_id=operator_id,
            name=f"Direct_{self.operator_code}",
            operator_code=self.operator_code,
            operators_type=self.operator_code,
            published_path=published_path,
            inputs=inputs
        )