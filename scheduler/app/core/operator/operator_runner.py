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

    async def load_operator(self, node, operator_dir=None):
        """
        异步动态加载算子函数
        :param node: 节点对象
        :param operator_dir: 已获取的算子目录
        :return: 算子目录路径
        """
        if operator_dir is not None:
            # 如果已传入算子目录，直接返回
            logger.info(f"使用已获取的算子目录: {operator_dir}")
            return operator_dir

        try:
            if not node.operator_code:
                raise RuntimeError(f"节点 {node.id} 缺少 operator_code 字段")

            # 防御性兜底：内置节点（code / llm_stream）不应到达算子加载流程
            if node.operator_code in ("code", "llm_stream"):
                raise RuntimeError(
                    f"节点 {node.id} 是内置节点（operator_code={node.operator_code!r}），"
                    f"不应进入算子下载流程；请检查 node_type 是否在前端/manager 上送时被丢弃。"
                )

            cache_manager = OperatorCacheManager()

            # 从节点中获取 published_path
            published_path = getattr(node, 'published_path', None)
            if not published_path:
                raise RuntimeError(
                    f"节点 {node.id} 缺少 published_path 字段，无法下载算子"
                )

            logger.info(
                f"异步加载算子 - operator_code: {node.operator_code}, "
                f"version: {node.operator_version}, published_path: {published_path}"
            )

            # 从节点中获取哈希值
            package_file_hash = getattr(node, 'package_file_hash', None)

            operator_dir = await cache_manager.get_operator_path(
                operator_code=node.operator_code,
                operator_version=node.operator_version,
                expected_hash=package_file_hash,
                published_path=published_path
            )

            if not operator_dir:
                raise RuntimeError(
                    f"未找到算子代码对应的本地算子: {node.operator_code}, "
                    f"版本: {node.operator_version or 'default'}"
                )

            logger.info(
                f"通过算子代码找到本地算子: {node.operator_code}, "
                f"版本: {node.operator_version or 'default'}"
            )

            return operator_dir

        except Exception as e:
            logger.error(
                f"加载算子失败: {node.operator_id}, "
                f"operator_code: {node.operator_code}, error: {e}"
            )
            raise

    async def run_operator(self, operator_dir, inputs, package_file_hash: str = None):
        """
        在进程沙箱中执行算子函数。

        :param operator_dir:        算子本地目录路径
        :param inputs:              算子输入参数
        :param package_file_hash:   算子包的 MD5 哈希，用于子进程内模块缓存的版本感知。
                                    相同目录但 hash 变化时，子进程会重新 import 算子代码。
        """
        logger.info(f"使用进程沙箱执行算子: {operator_dir.name}")

        try:
            # 获取trace_id
            trace_id = self._get_trace_id()

            result = await ProcessSandbox.load_and_execute(
                operator_dir,
                inputs,
                trace_id,
                cache_version=package_file_hash
            )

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