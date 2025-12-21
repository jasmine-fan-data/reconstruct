# -*- coding: utf-8 -*-

"""
算子单独执行器
复用现有架构中的节点执行逻辑，保持一致性
"""
import time
from datetime import datetime
from typing import Dict, Any
from loguru import logger

from ...core.context_manager import ContextManager
from .node_runner import NodeRunner


class OperatorExecutor:
    """算子单独执行器"""

    def __init__(self, operator_code: str, trace_id: str = None):
        self.operator_code = operator_code
        self.trace_id = trace_id or f"op-{int(time.time() * 1000)}"
        self.run_id = f"run-{int(time.time() * 1000)}"
        self.start_time = None
        self.end_time = None
        self.start_timestamp = None
        self.end_timestamp = None

        logger.info(f"OperatorExecutor初始化 - operator_code: {operator_code}, trace_id: {self.trace_id}")

    def _get_formatted_time(self):
        """获取格式化的时间字符串"""
        return datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    async def execute(self, inputs: Dict[str, Any], stream: bool = False):
        """执行算子"""
        self.start_time = self._get_formatted_time()
        self.start_timestamp = time.time()

        # 保存原始输入
        original_inputs = inputs.copy()

        try:
            # 创建虚拟节点
            from ...models.flow_schema import FlowNode

            # 为虚拟节点添加 published_path 字段
            virtual_node = FlowNode(
                id=f"virtual_{self.operator_code}",
                operator_id=f"virtual_{self.operator_code}",
                name=f"Virtual_{self.operator_code}",
                operator_code=self.operator_code,
                published_path=f"operators/virtual/{self.operator_code}.zip",
                inputs=inputs
            )

            # 创建最小化的上下文
            messages = inputs.get('messages', [])
            ctx = ContextManager(messages)

            # 创建节点日志
            node_log = {
                "node": virtual_node.name,
                "node_id": virtual_node.id,
                "operator_id": virtual_node.operator_id,
                "operator_code": virtual_node.operator_code,
                "operator_type": "virtual",
                "status": "success",
                "latency_ms": 0,
                "error": None,
                "inputs": inputs,
                "output": None,
                "start_time": self.start_time,
                "end_time": None
            }

            logs = [node_log]

            # 创建节点运行器并执行
            runner = NodeRunner(ctx, logs)

            if stream:
                # 流式执行
                result = await self._execute_streaming(runner, virtual_node, ctx)
            else:
                # 非流式执行
                result = await self._execute_non_streaming(runner, virtual_node, ctx)

            # 更新结束时间
            self.end_time = self._get_formatted_time()
            self.end_timestamp = time.time()

            # 更新日志状态
            node_log["end_time"] = self.end_time
            node_log["latency_ms"] = int((self.end_timestamp - self.start_timestamp) * 1000)
            node_log["output"] = result

            # 构建响应
            response_data = {
                "run_id": self.run_id,
                "trace_id": self.trace_id,
                "status": node_log["status"],
                "start_time": self.start_time,
                "end_time": self.end_time,
                "latency_ms": node_log["latency_ms"],
                "operator_code": self.operator_code,
                "output": result,
                "inputs": original_inputs
            }

            logger.info(f"算子执行完成 - operator_code: {self.operator_code}, status: {node_log['status']}")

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
                "output": {
                    "error": str(e),
                    "message": "operator_execution_failed"
                },
                "inputs": original_inputs
            }

            return error_response

    async def _execute_non_streaming(self, runner: NodeRunner, node, ctx):
        """非流式执行"""
        try:
            # 直接加载并执行算子
            operator = runner._load_operator(node)

            # 渲染输入
            resolved_inputs = ctx.render_value(node.inputs)

            # 执行算子
            result = operator(resolved_inputs)
            if hasattr(result, "__await__"):
                result = await result

            return result
        except Exception as e:
            logger.error(f"算子执行失败: {e}")
            raise

    async def _execute_streaming(self, runner: NodeRunner, node, ctx):
        """流式执行"""
        try:
            # 直接加载算子
            operator = runner._load_operator(node)

            # 渲染输入
            resolved_inputs = ctx.render_value(node.inputs)

            # 确保流式配置
            if "llm_service" in resolved_inputs and isinstance(resolved_inputs["llm_service"], dict):
                resolved_inputs["llm_service"]["stream"] = True

            # 执行算子，返回生成器
            result = operator(resolved_inputs)
            if hasattr(result, "__await__"):
                result = await result

            return result
        except Exception as e:
            logger.error(f"算子流式执行失败: {e}")
            raise