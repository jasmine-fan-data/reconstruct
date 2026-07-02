# -*- coding: utf-8 -*-

import json
from typing import Any, Dict, Tuple

from log import logger
from response import ResMsg, ResponseCode, ResponseMessage
from core import evaluate_retrieval


DEFAULT_RESULT: Dict[str, Any] = {
    "is_sufficient": False,
    "action": "fallback",
    "reason": "评估过程异常",
    "doc_count": 0,
    "quality_doc_count": 0,
    "max_score": 0.0,
    "avg_score": 0.0,
    "score_gap_ratio": 0.0,
}


def _is_integer_value(value: Any) -> bool:
    """判断输入是否为整数值，避免 1.5 被 int() 静默截断。"""
    if isinstance(value, bool):
        return False
    if isinstance(value, int):
        return True
    if isinstance(value, str):
        return value.strip().isdigit()
    return False


def _is_number_value(value: Any) -> bool:
    """判断输入是否为普通数值。"""
    if isinstance(value, bool):
        return False
    try:
        float(value)
    except (TypeError, ValueError):
        return False
    return True


def _validate(inputs: Dict[str, Any]) -> Tuple[bool, str]:
    """校验入口参数。

    Args:
        inputs: 输入参数。

    Returns:
        (是否通过, 错误信息)。校验通过时错误信息为空。
    """
    question = inputs.get("question")
    if not question or not str(question).strip():
        return False, "question is required"

    candidate_docs = inputs.get("candidate_docs")
    if candidate_docs is None:
        return False, "candidate_docs is required"
    if not isinstance(candidate_docs, list):
        return False, "candidate_docs must be a list"
    for idx, doc in enumerate(candidate_docs):
        if not isinstance(doc, dict):
            return False, f"candidate_docs[{idx}] must be an object"

    min_docs = inputs.get("min_docs", 1)
    if min_docs is not None:
        if not _is_integer_value(min_docs):
            return False, "min_docs must be an integer between 0 and 100"
        min_docs_val = int(min_docs)
        if not (0 <= min_docs_val <= 100):
            return False, "min_docs must be between 0 and 100"

    min_top_score = inputs.get("min_top_score", 0.3)
    if min_top_score is not None:
        if not _is_number_value(min_top_score):
            return False, "min_top_score must be a number between 0 and 1"
        min_top_score_val = float(min_top_score)
        if not (0.0 <= min_top_score_val <= 1.0):
            return False, "min_top_score must be between 0 and 1"

    return True, ""


def run(inputs: Dict[str, Any]) -> Dict[str, Any]:
    """Retrieval quality evaluator entry point.

    Args:
        inputs: Input data dict with question, candidate_docs, and optional config.

    Returns:
        dict: Standard response with code/msg/data.
    """
    resp = ResMsg()
    try:
        # === 1. Parameter validation ===
        valid, err_msg = _validate(inputs)
        if not valid:
            resp.update(
                code=ResponseCode.PARAM_FAIL,
                msg=f"{ResponseMessage.PARAM_FAIL}: {err_msg}",
                data={},
            )
            return resp.data

        # === 2. Parameter extraction ===
        question = str(inputs.get("question", "")).strip()
        candidate_docs = inputs.get("candidate_docs", [])
        min_docs_raw = inputs.get("min_docs", 1)
        min_docs = 1 if min_docs_raw in (None, "") else int(min_docs_raw)
        min_top_score_raw = inputs.get("min_top_score", 0.3)
        min_top_score = 0.3 if min_top_score_raw in (None, "") else float(min_top_score_raw)
        doc_score_field = str(inputs.get("doc_score_field", "score")).strip() or "score"
        doc_chunk_field = str(inputs.get("doc_chunk_field", "content")).strip() or "content"

        # === 3. Business logic ===
        result = evaluate_retrieval(
            question=question,
            candidate_docs=candidate_docs,
            min_docs=min_docs,
            doc_score_field=doc_score_field,
            doc_chunk_field=doc_chunk_field,
            min_top_score=min_top_score,
        )

        # === 4. Response code ===
        resp.update(code=ResponseCode.SUCCESS, msg=ResponseMessage.SUCCESS, data=result)
        return resp.data

    except Exception:
        logger.exception("retrieval_evaluator 算子执行异常")
        resp.update(code=ResponseCode.BUSINESS_FAIL, msg=ResponseMessage.BUSINESS_FAIL, data=DEFAULT_RESULT.copy())
        return resp.data


if __name__ == "__main__":
    demo_input = {
        "question": "信用卡怎么提升额度？",
        "candidate_docs": [
            {"content": "信用卡提额需要良好的用卡记录和按时还款记录，可通过手机银行或客服热线申请。", "score": 0.92},
            {"content": "信用卡被冻结通常是由于风险监控触发，可致电客服解冻。", "score": 0.45},
        ],
        "min_docs": 1,
        "min_top_score": 0.3,
        "doc_score_field": "score",
        "doc_chunk_field": "content",
    }
    result = run(demo_input)
    print(json.dumps(result, ensure_ascii=False, indent=2))
