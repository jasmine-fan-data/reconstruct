# -*- coding: utf-8 -*-

import json
import math
from typing import Any, Dict, List, Tuple

from log import logger
from response import ResMsg, ResponseCode, ResponseMessage
from core import evaluate_answer


def _parse_candidate_docs(raw: Any) -> List[Dict[str, Any]]:
    """将 candidate_docs 参数解析为列表。

    支持以下输入格式：
    - list: 直接使用
    - str: 尝试 JSON 解析为列表
    - 其他: 返回空列表

    Args:
        raw: 原始 candidate_docs 输入。

    Returns:
        解析后的文档列表。
    """
    if isinstance(raw, list):
        return raw
    if isinstance(raw, str):
        raw = raw.strip()
        if not raw:
            return []
        try:
            parsed = json.loads(raw)
            return parsed if isinstance(parsed, list) else []
        except (json.JSONDecodeError, TypeError):
            logger.warning("candidate_docs JSON 解析失败，将作为空列表处理")
            return []
    return []


def _validate(inputs: Dict[str, Any]) -> Tuple[bool, str]:
    """校验输入参数。

    Args:
        inputs: 输入数据字典。

    Returns:
        (是否通过, 错误消息)。
    """
    question = inputs.get("question")
    if not question or not str(question).strip():
        return False, "question is required"

    answer = inputs.get("answer")
    if not answer or not str(answer).strip():
        return False, "answer is required"

    llm_service = inputs.get("llm_service")
    if not isinstance(llm_service, dict):
        return False, "llm_service is required"
    for field in ("base_url", "api_key", "model_name"):
        if not llm_service.get(field):
            return False, f"llm_service.{field} is required"

    score_threshold = inputs.get("score_threshold", 3.0)
    if score_threshold in (None, ""):
        score_threshold = 3.0
    if isinstance(score_threshold, bool):
        return False, "score_threshold must be a number between 1.0 and 5.0"
    try:
        score_threshold_value = float(score_threshold)
    except (TypeError, ValueError):
        return False, "score_threshold must be a number between 1.0 and 5.0"
    if not math.isfinite(score_threshold_value) or not 1.0 <= score_threshold_value <= 5.0:
        return False, "score_threshold must be between 1.0 and 5.0"

    return True, ""


def run(inputs: Dict[str, Any]) -> Dict[str, Any]:
    """答案质量评估算子入口函数。

    Args:
        inputs: 输入数据字典，包含以下参数：
            - question (str): 用户原始问题
            - answer (str): 待评估的答案文本
            - candidate_docs (list|str): 候选文档列表（可选，支持 JSON 字符串）
            - llm_service (dict): LLM 服务配置
            - score_threshold (float): 总分阈值，默认 3.0
            - doc_chunk_field (str): 文档切片字段名，默认 "content"

    Returns:
        dict: 标准响应格式，包含 code、msg、data 三个字段。
    """
    resp = ResMsg()
    try:
        # === 1. 参数校验 ===
        valid, err_msg = _validate(inputs)
        if not valid:
            resp.update(code=ResponseCode.PARAM_FAIL, msg=f"{ResponseMessage.PARAM_FAIL}: {err_msg}", data={})
            return resp.data

        # === 2. 参数提取 ===
        question = str(inputs.get("question", "")).strip()
        answer = str(inputs.get("answer", "")).strip()
        candidate_docs = _parse_candidate_docs(inputs.get("candidate_docs"))
        llm_service = inputs.get("llm_service", {})
        score_threshold_raw = inputs.get("score_threshold", 3.0)
        score_threshold = 3.0 if score_threshold_raw in (None, "") else float(score_threshold_raw)
        doc_chunk_field = str(inputs.get("doc_chunk_field", "content")).strip() or "content"

        # === 3. 业务逻辑处理 ===
        has_docs = bool(candidate_docs)
        result = evaluate_answer(
            question=question,
            answer=answer,
            candidate_docs=candidate_docs,
            llm_service=llm_service,
            score_threshold=score_threshold,
            doc_chunk_field=doc_chunk_field,
        )

        # === 4. 判断返回码 ===
        is_llm_failure = (
            result["relevance_score"] == 0
            and result["factual_consistency_score"] == 0
            and result["completeness_score"] == 0
        )
        if is_llm_failure:
            resp.update(code=ResponseCode.BUSINESS_FAIL, msg=ResponseMessage.BUSINESS_FAIL, data=result)
        else:
            msg = (
                ResponseMessage.SUCCESS if has_docs else f"{ResponseMessage.SUCCESS}: 无参考文档，事实一致性评估已跳过"
            )
            resp.update(code=ResponseCode.SUCCESS, msg=msg, data=result)

        return resp.data

    except Exception:
        logger.exception("answer_evaluator 算子执行异常")
        resp.update(
            code=ResponseCode.BUSINESS_FAIL,
            msg=ResponseMessage.BUSINESS_FAIL,
            data={
                "relevance_score": 0,
                "relevance_reason": "",
                "factual_consistency_score": 0,
                "factual_consistency_reason": "",
                "completeness_score": 0,
                "completeness_reason": "",
                "overall_score": 0.0,
                "is_passed": False,
            },
        )
        return resp.data


if __name__ == "__main__":
    demo_input = {
        "question": "信用卡怎么提升额度？",
        "answer": "提升信用卡额度需要保持良好的用卡记录、按时还款，并可通过手机银行或拨打客服热线申请提额。",
        "candidate_docs": json.dumps(
            [
                {
                    "retriever_from": "emb_res",
                    "content_no": "doc_001",
                    "content": "信用卡提额需要良好的用卡记录和按时还款记录，可通过手机银行或客服热线申请。",
                    "score": 0.92,
                    "metadata": {"doc_id": "d001", "name": "信用卡使用指南.pdf"},
                }
            ],
            ensure_ascii=False,
        ),
        "llm_service": {
            "base_url": "https://api.siliconflow.cn/v1/chat/completions",
            "api_key": "sk-piejpyvjrgkgqvfyggniqrfvdgicejhubzqxqhfezopbdyxm",
            "model_name": "Qwen/Qwen3-14B",
        },
        "score_threshold": 3.0,
        "doc_chunk_field": "content",
    }
    result = run(demo_input)
    print(json.dumps(result, ensure_ascii=False, indent=2))
