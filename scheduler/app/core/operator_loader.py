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
    6: {"name": "doc_filter", "entry": "main:run"},
    7: {"name": "answer_aggregator", "entry": "main:run"},
}


def _prepare_sys_path(operator_dir: Path):
    operator_dir = operator_dir.resolve()
    path_str = str(operator_dir)

    if path_str not in sys.path:
        sys.path.insert(0, path_str)
        importlib.invalidate_caches()
        logger.info(f"[loader] sys.path += {path_str}")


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

    _prepare_sys_path(operator_dir)

    logger.info(f"[loader] loading operator: id={operator_id}, name={operator_name}, dir={operator_dir}")

    module = importlib.import_module(module_name)
    func = getattr(module, func_name, None)

    if func is None:
        raise RuntimeError(f"cannot find entry function: {entry}")

    return func
