# -*- coding: utf-8 -*-

from typing import Dict, Any, Optional, List
from loguru import logger

from ...models.flow_schema import OperatorInfo


class DynamicOperatorRegistry:
    """动态算子注册表，基于请求中的operators字段构建"""

    def __init__(self, operators: List[OperatorInfo]):
        self.operators = operators
        self._registry = self._build_registry()
        logger.info(f"动态算子注册表初始化完成，包含 {len(self._registry)} 个算子")

    def _build_registry(self) -> Dict[str, Dict[str, Any]]:
        """根据请求中的operators构建注册表"""
        registry = {}

        for op in self.operators:
            registry[op.operators_type] = {
                "operator_id": op.operators_id,
                "published_path": op.published_path,
                "entry": "main:run"
            }
            logger.debug(f"注册算子: {op.operators_type} -> {op.operators_id}")

        return registry

    def get_operator_id_by_type(self, operator_type: str) -> Optional[str]:
        """根据算子类型获取算子ID"""
        if operator_type in self._registry:
            return self._registry[operator_type]["operator_id"]
        return None

    def get_operator_entry_by_type(self, operator_type: str) -> Optional[str]:
        """根据算子类型获取入口函数"""
        if operator_type in self._registry:
            return self._registry[operator_type]["entry"]
        return None

    def get_operator_info(self, operator_type: str) -> Optional[Dict[str, Any]]:
        """根据算子类型获取完整信息"""
        return self._registry.get(operator_type)

    def get_all_operators(self) -> Dict[str, Dict[str, Any]]:
        """获取所有算子信息"""
        return self._registry.copy()

    def get_operator_type_by_id(self, operator_id: str) -> Optional[str]:
        """根据算子ID获取算子类型"""
        for op_type, info in self._registry.items():
            if info.get("operator_id") == operator_id:
                return op_type
        return None

    def get_published_path_by_type(self, operator_type: str) -> Optional[str]:
        """根据算子类型获取发布路径"""
        if operator_type in self._registry:
            return self._registry[operator_type]["published_path"]
        return None