# -*- coding: utf-8 -*-

import sys
import io
import yaml
import re
from pathlib import Path
from loguru import logger

from .operator_cache import OperatorCacheManager
from .operator_importer import OperatorImporter


class OperatorRunner:
    """算子运行器，负责加载和执行算子"""

    def __init__(self, ctx, node_logs):
        self.ctx = ctx
        self.node_logs = node_logs
        # 从 ctx 中读取需要跳过执行的算子 ID（用于流式等特殊模式）
        skip_ids = getattr(ctx, "skip_operator_ids", None)
        self.skip_operator_ids = set(skip_ids) if skip_ids else set()

    def load_operator(self, node):
        """动态加载算子函数 - 根据 operator_code 和版本查找"""
        try:
            if not node.operator_code:
                raise RuntimeError(f"节点 {node.id} 缺少 operator_code 字段")

            cache_manager = OperatorCacheManager()

            # 获取节点的 published_path 用于下载
            node_published_path = getattr(node, 'published_path', None)

            # 获取算子版本
            operator_version = getattr(node, 'operator_version', None)

            # 如果没有明确版本，尝试从published_path中提取
            if not operator_version and node_published_path:
                operator_version = self._extract_version_from_path(node_published_path)

            logger.info(
                f"Loading operator - operator_code: {node.operator_code}, published_path: {node_published_path}, version: {operator_version}")

            operator_dir = cache_manager.get_operator_path_by_code(
                node.operator_code,
                node_published_path,
                operator_version
            )

            if not operator_dir:
                raise RuntimeError(f"未找到算子代码对应的本地算子: {node.operator_code}, 版本: {operator_version}")

            logger.info(f"通过算子代码找到本地算子: {node.operator_code}, 版本: {operator_version}")
            return self._import_operator_from_dir(operator_dir)

        except Exception as e:
            logger.error(f"加载算子失败: {node.operator_id}, operator_code: {node.operator_code}, error: {e}")
            raise

    def _extract_version_from_path(self, published_path: str) -> str:
        """从published_path中提取版本信息，支持新格式"""
        if not published_path:
            return None

        # 匹配新格式：operators/answer_aggregator_1_0_1.zip
        new_pattern = r'(\d+_\d+_\d+)\.zip$'
        match = re.search(new_pattern, published_path)
        if match:
            # 将下划线转换回点号：1_0_1 -> 1.0.1
            return match.group(1).replace('_', '.')

        # 匹配旧格式：operators/intent_classifier/1.0.2.zip
        old_pattern = r'(\d+\.\d+\.\d+)\.zip$'
        match = re.search(old_pattern, published_path)
        if match:
            return match.group(1)

        return None

    def _import_operator_from_dir(self, operator_dir: Path):
        """从算子目录导入算子"""
        logger.info(f"从目录导入算子: {operator_dir}")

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

    async def run_operator(self, operator, inputs):
        """执行算子函数"""
        original_stdout = sys.stdout
        original_stderr = sys.stderr
        suppressed_output = io.StringIO()

        try:
            sys.stdout = suppressed_output
            sys.stderr = suppressed_output

            result = operator(inputs)
            if hasattr(result, "__await__"):
                result = await result

        finally:
            sys.stdout = original_stdout
            sys.stderr = original_stderr

            suppressed_text = suppressed_output.getvalue()
            if suppressed_text.strip():
                logger.debug(f"算子内部输出已被抑制: {suppressed_text[:200]}...")

        return result
