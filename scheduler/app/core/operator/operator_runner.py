# -*- coding: utf-8 -*-

from loguru import logger

from .operator_cache import OperatorCacheManager
from .operator_sandbox import ProcessSandbox


class OperatorRunner:
    """算子运行器，负责加载和执行算子"""

    def __init__(self, ctx, node_logs):
        self.ctx = ctx
        self.node_logs = node_logs
        skip_ids = getattr(ctx, "skip_operator_ids", None)
        self.skip_operator_ids = set(skip_ids) if skip_ids else set()

    async def load_operator(self, node):
        """异步动态加载算子函数"""
        try:
            if not node.operator_code:
                raise RuntimeError(f"节点 {node.id} 缺少 operator_code 字段")

            cache_manager = OperatorCacheManager()

            logger.info(
                f"异步加载算子 - operator_code: {node.operator_code}, version: {node.operator_version}")

            # 从节点中获取哈希值
            package_file_hash = getattr(node, 'package_file_hash', None)

            operator_dir = await cache_manager.get_operator_path(
                operator_code=node.operator_code,
                operator_version=node.operator_version,
                expected_hash=package_file_hash
            )

            if not operator_dir:
                raise RuntimeError(f"未找到算子代码对应的本地算子: {node.operator_code}, 版本: {node.operator_version or 'default'}")

            logger.info(f"通过算子代码找到本地算子: {node.operator_code}, 版本: {node.operator_version or 'default'}")

            return operator_dir

        except Exception as e:
            logger.error(f"加载算子失败: {node.operator_id}, operator_code: {node.operator_code}, error: {e}")
            raise

    async def run_operator(self, operator_dir, inputs):
        """在进程沙箱中执行算子函数"""
        logger.info(f"使用进程沙箱执行算子: {operator_dir.name}")

        try:
            # 获取trace_id
            trace_id = self._get_trace_id()

            result = await ProcessSandbox.load_and_execute(operator_dir, inputs, trace_id)

            logger.info(f"进程沙箱执行完成: {operator_dir.name}")
            return result

        except Exception as e:
            logger.error(f"进程沙箱执行失败: {operator_dir.name}, error: {e}")
            raise

    def _get_trace_id(self):
        """获取trace_id"""
        if hasattr(self.ctx, 'trace_id') and self.ctx.trace_id:
            return self.ctx.trace_id
        return 'unknown_trace_id'