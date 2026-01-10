# -*- coding: utf-8 -*-

import asyncio
import sys
import io
import yaml
from pathlib import Path
from loguru import logger
import logging

from .operator_cache import OperatorCacheManager
from .operator_importer import OperatorImporter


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

            # 异步获取算子路径
            operator_dir = await cache_manager.get_operator_path(
                operator_code=node.operator_code,
                operator_version=node.operator_version
            )

            if not operator_dir:
                raise RuntimeError(f"未找到算子代码对应的本地算子: {node.operator_code}, 版本: {node.operator_version or 'default'}")

            logger.info(f"通过算子代码找到本地算子: {node.operator_code}, 版本: {node.operator_version or 'default'}")
            return self._import_operator_from_dir(operator_dir)

        except Exception as e:
            logger.error(f"加载算子失败: {node.operator_id}, operator_code: {node.operator_code}, error: {e}")
            raise

    def _import_operator_from_dir(self, operator_dir: Path):
        """从算子目录导入算子"""
        logger.info(f"从目录导入算子: {operator_dir}")

        # 清理导入缓存
        self._cleanup_import_cache(operator_dir)

        # 读取operator.yml获取算子配置
        operator_yml_path = operator_dir / "operator.yml"
        if not operator_yml_path.exists():
            raise FileNotFoundError(f"算子配置文件不存在: {operator_yml_path}")

        with open(operator_yml_path, 'r', encoding='utf-8') as f:
            operator_config = yaml.safe_load(f)

        operator_name = operator_config.get('operator_name', 'unknown')
        operator_version = operator_config.get('operator_version', 'unknown')
        logger.info(f"算子配置加载成功: {operator_name} v{operator_version}")

        try:
            run_func = OperatorImporter.import_operator(operator_dir)
            logger.info(f"算子导入成功: {operator_dir.name}")
            return run_func
        except Exception as e:
            logger.error(f"导入算子失败: {operator_dir.name}, error: {e}")
            raise

    def _cleanup_import_cache(self, operator_dir: Path):
        """清理可能冲突的导入缓存"""

        operator_name = operator_dir.name
        modules_to_remove = []

        for module_name in list(sys.modules.keys()):
            # 移除与当前算子相关的模块缓存
            if (module_name == operator_name or
                    module_name.startswith(f"{operator_name}.") or
                    module_name.startswith("operator_")):
                modules_to_remove.append(module_name)

        for module_name in modules_to_remove:
            sys.modules.pop(module_name, None)

        if modules_to_remove:
            logger.debug(f"已清理模块缓存: {modules_to_remove}")

    async def run_operator(self, operator, inputs):
        """异步执行算子函数"""
        original_stdout = sys.stdout
        original_stderr = sys.stderr
        suppressed_output = io.StringIO()

        try:
            # 重定向标准输出和错误
            sys.stdout = suppressed_output
            sys.stderr = suppressed_output

            # 临时禁用logging输出
            logging.disable(logging.CRITICAL)

            # 检查算子是否是可等待的
            if asyncio.iscoroutinefunction(operator):
                result = await operator(inputs)
            else:
                # 在事件循环中执行同步算子
                loop = asyncio.get_event_loop()
                result = await loop.run_in_executor(None, lambda: operator(inputs))

            # 增加对算子返回状态的检查
            if isinstance(result, dict):
                code = result.get('code')
                if code not in [200, None]:
                    error_msg = result.get('msg', '算子执行失败')
                    raise RuntimeError(f"算子执行失败: {error_msg}")

        finally:
            # 恢复logging
            logging.disable(logging.NOTSET)

            # 恢复标准输出和错误
            sys.stdout = original_stdout
            sys.stderr = original_stderr

            suppressed_text = suppressed_output.getvalue()
            if suppressed_text.strip():
                logger.debug(f"算子内部输出已被抑制: {suppressed_text[:200]}...")

        return result