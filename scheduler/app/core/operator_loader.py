# scheduler/app/core/operator_loader.py
from __future__ import annotations

import importlib
import sys
from pathlib import Path
from typing import Dict, Any, Callable
from loguru import logger

from .operator_cache import OperatorCacheManager

# 算子注册表
OPERATOR_REGISTRY: Dict[int, Dict[str, str]] = {
    1: {"name": "query_rewriter", "entry": "main:run"},
    2: {"name": "intent_classifier", "entry": "main:run"},
    3: {"name": "faq_retriever", "entry": "main:run"},
    4: {"name": "hybrid_retriever", "entry": "main:run"},
    5: {"name": "doc_reranker", "entry": "main:run"},
    6: {"name": "data_filter", "entry": "main:run"},
    7: {"name": "answer_aggregator", "entry": "main:run"},
}

# 全局变量跟踪已加载的算子路径
_loaded_operator_paths = set()


def load_operator(operator_id: int) -> Callable[[Dict[str, Any]], Dict[str, Any]]:
    """加载算子函数（带缓存机制）"""
    if operator_id not in OPERATOR_REGISTRY:
        raise ValueError(f"operator_id {operator_id} 不在注册表中")

    meta = OPERATOR_REGISTRY[operator_id]
    operator_name = meta["name"]
    entry = meta["entry"]

    # 获取算子路径（带缓存机制）
    cache_manager = OperatorCacheManager()
    operator_dir = cache_manager.get_operator_path(operator_name)

    if operator_dir is None:
        raise RuntimeError(f"无法获取算子目录: {operator_name}")

    module_name, func_name = entry.split(":")

    # 准备系统路径
    operator_path = _prepare_sys_path(operator_dir, operator_name)

    logger.info(f"加载算子: id={operator_id}, name={operator_name}, dir={operator_dir}")

    try:
        # 配置算子日志
        _configure_operator_logging()

        # 动态加载模块
        module_key = f"{operator_name}.{module_name}"
        if module_key in sys.modules:
            # 如果模块已加载，先移除再重新加载
            del sys.modules[module_key]
            importlib.invalidate_caches()

        # 导入模块
        module = importlib.import_module(module_name)

        # 重新加载以确保最新代码
        module = importlib.reload(module)

    except Exception as e:
        logger.error(f"导入模块失败 {module_name}: {e}")
        # 清理模块缓存后重试
        importlib.invalidate_caches()
        if module_name in sys.modules:
            del sys.modules[module_name]
        module = importlib.import_module(module_name)

    func = getattr(module, func_name, None)
    if func is None:
        raise RuntimeError(f"找不到入口函数: {entry}")

    return func


def _prepare_sys_path(operator_dir: Path, operator_name: str) -> str:
    """准备系统路径，返回算子路径"""
    operator_path = str(operator_dir.resolve())

    # 移除旧的算子路径
    _remove_old_operator_paths(operator_name)

    # 添加新路径
    if operator_path not in sys.path:
        sys.path.insert(0, operator_path)
        _loaded_operator_paths.add(operator_path)
        importlib.invalidate_caches()
        logger.debug(f"添加算子路径: {operator_path}")

    return operator_path


def _remove_old_operator_paths(current_operator: str):
    """移除旧的算子路径，保留当前算子路径"""
    paths_to_remove = []
    for p in list(sys.path):
        if "operators" in p and p in _loaded_operator_paths:
            if current_operator not in p:
                sys.path.remove(p)
                _loaded_operator_paths.discard(p)
                paths_to_remove.append(p)

    if paths_to_remove:
        logger.debug(f"移除旧算子路径: {paths_to_remove}")


def _configure_operator_logging():
    """配置算子日志"""
    import logging
    for handler in logging.root.handlers[:]:
        logging.root.removeHandler(handler)
    logging.basicConfig(level=logging.WARNING)