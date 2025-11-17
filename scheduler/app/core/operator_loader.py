from __future__ import annotations
from typing import Callable, Dict, Any
import importlib
from loguru import logger

# 简单的算子注册表（Mock 场景）
# key: operator_id（与 flow_json 中保持一致）
# value: "package.module:function"
OPERATOR_REGISTRY: Dict[int, str] = {
    1: "operators.operator1_query_rewriter.main:run",
    2: "operators.operator2_faq_retriever.main:run",
}


def load_operator(operator_id: int) -> Callable[[Dict[str, Any]], Dict[str, Any]]:
    """根据 operator_id 加载算子函数。

    实际环境中可以替换为：
    - 从数据库查询算子描述（entry = package.module:function）；
    - 从对象存储拉取算子包并动态安装；
    - 结合版本号、租户信息等做隔离。

    当前实现仅用于 Mock 演示。
    """
    if operator_id not in OPERATOR_REGISTRY:
        raise ValueError(f"operator_id {operator_id} not found in registry")

    entry = OPERATOR_REGISTRY[operator_id]
    module_path, func_name = entry.split(":")

    logger.info("load operator: id=%s, entry=%s", operator_id, entry)
    module = importlib.import_module(module_path)
    func = getattr(module, func_name, None)
    if func is None:
        raise ValueError(f"operator entry not found: {entry}")
    return func
