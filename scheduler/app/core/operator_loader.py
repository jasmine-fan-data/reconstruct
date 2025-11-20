from __future__ import annotations

import importlib
import sys
from pathlib import Path
from typing import Dict, Any, Callable

from loguru import logger

# 项目根目录 znwd-engine/
PROJECT_ROOT = Path(__file__).resolve().parents[3]

# 本地 operators 目录：znwd-engine/operators/
OPERATORS_ROOT = PROJECT_ROOT / "operators"

OPERATOR_REGISTRY: Dict[int, Dict[str, str]] = {
    1: {"name": "query_rewriter", "entry": "main:run"},
    2: {"name": "intent_classifier", "entry": "main:run"},
    3: {"name": "faq_retriever", "entry": "main:run"},
    4: {"name": "hybrid_retriever", "entry": "main:run"},
    5: {"name": "doc_reranker", "entry": "main:run"},
    6: {"name": "data_filter", "entry": "main:run"},
    7: {"name": "answer_aggregator", "entry": "main:run"},
}


def _remove_old_operator_paths():
    """
    强制移除 sys.path 中的旧 operators 路径，防止加载旧算子版本。
    """
    removed = []
    for p in list(sys.path):
        if "operators" in p and ("query_rewriter" in p or
                                 "intent_classifier" in p or
                                 "faq_retriever" in p or
                                 "hybrid_retriever" in p or
                                 "doc_reranker" in p or
                                 "data_filter" in p or
                                 "answer_aggregator" in p):
            sys.path.remove(p)
            removed.append(p)

    # if removed:
    #     logger.warning(f"[loader] removed old operator paths: {removed}")


def _prepare_sys_path(operator_dir: Path):
    """
    把当前 operator 目录加入 sys.path
    """
    operator_path = str(operator_dir.resolve())

    # 删除旧路径
    _remove_old_operator_paths()

    # 添加新路径
    if operator_path not in sys.path:
        sys.path.insert(0, operator_path)
        importlib.invalidate_caches()
        logger.info(f"[loader] sys.path += {operator_path}")


def _configure_operator_logging():
    """
    配置算子日志，避免重复输出。
    算子应该使用自己的日志配置，不应该干扰主程序的日志。
    """
    import logging

    # 禁用算子模块的根日志处理器，避免重复输出
    logging.getLogger().handlers = []

    # 设置算子日志级别为 WARNING，减少冗余输出
    logging.getLogger().setLevel(logging.WARNING)


def load_operator(operator_id: int) -> Callable[[Dict[str, Any]], Dict[str, Any]]:
    if operator_id not in OPERATOR_REGISTRY:
        raise ValueError(f"operator_id {operator_id} not exists in registry")

    meta = OPERATOR_REGISTRY[operator_id]
    operator_name = meta["name"]
    entry = meta["entry"]

    operator_dir = OPERATORS_ROOT / operator_name
    if not operator_dir.exists():
        raise FileNotFoundError(f"operator dir not found: {operator_dir}")

    module_name, func_name = entry.split(":")

    # 加载算子目录
    _prepare_sys_path(operator_dir)

    logger.info(
        f"[loader] loading operator: id={operator_id}, name={operator_name}, dir={operator_dir}"
    )

    try:
        # 配置算子日志，避免重复输出
        _configure_operator_logging()

        # 强制重新加载模块，避免缓存加载旧版本
        if module_name in sys.modules:
            module = importlib.reload(sys.modules[module_name])
        else:
            module = importlib.import_module(module_name)

    except Exception as e:
        logger.error(f"导入模块失败 {module_name}: {e}")
        importlib.invalidate_caches()
        module = importlib.import_module(module_name)

    func = getattr(module, func_name, None)
    if func is None:
        raise RuntimeError(f"cannot find entry function: {entry}")

    return func