# -*- coding: utf-8 -*-

import json
import re
from typing import Any, Dict, List, Optional

import requests

from log import logger


# Default evaluation result when errors occur
DEFAULT_RESULT: Dict[str, Any] = {
    "relevance_score": 0,
    "relevance_reason": "",
    "factual_consistency_score": 0,
    "factual_consistency_reason": "",
    "completeness_score": 0,
    "completeness_reason": "",
    "overall_score": 0.0,
    "is_passed": False,
}

# Required keys in LLM JSON response
REQUIRED_SCORE_KEYS = {
    "relevance_score",
    "relevance_reason",
    "factual_consistency_score",
    "factual_consistency_reason",
    "completeness_score",
    "completeness_reason",
}


def build_evaluation_prompt(
    question: str,
    answer: str,
    candidate_docs: List[Dict[str, Any]],
    doc_chunk_field: str = "content",
) -> str:
    """Build the evaluation prompt with scoring criteria.

    Args:
        question: The original user question.
        answer: The generated answer to evaluate.
        candidate_docs: Reference documents for factual checking.
        doc_chunk_field: Field name in each doc that holds the text content.

    Returns:
        str: The complete user prompt for LLM evaluation.
    """
    # Format reference documents
    if candidate_docs:
        doc_texts = "\n".join(
            f"文档{idx + 1}：{doc.get(doc_chunk_field, '')}" for idx, doc in enumerate(candidate_docs)
        )
        docs_section = f"参考文档：\n{doc_texts}"
    else:
        docs_section = "参考文档：无（无法进行事实一致性评估）"

    return f"""请对以下答案进行质量评估，从三个维度分别打分（1-5分）并给出简短理由。

用户问题：{question}

待评估答案：{answer}

{docs_section}

评分标准：

相关性（1-5分）：
- 1分：答案与问题完全无关
- 2分：答案与问题有少量关联，但大部分内容跑题
- 3分：答案部分回应了问题，但存在偏差
- 4分：答案较好地回应了问题，偶有不精确之处
- 5分：答案精确、直接地回应了问题的所有要点

事实一致性（1-5分）：
- 1分：答案包含严重的事实错误或大量幻觉内容
- 2分：答案存在明显的事实不一致
- 3分：答案大部分内容有依据，但部分陈述无法验证
- 4分：答案内容基本可在参考文档中找到依据，个别细节存疑
- 5分：答案中的所有事实均可在参考文档中找到明确依据
注意：若无参考文档，事实一致性评分为0分，理由为"无参考文档，无法评估"

完整性（1-5分）：
- 1分：答案几乎未回答问题的任何要点
- 2分：答案仅覆盖了问题的小部分要点
- 3分：答案覆盖了主要要点，但遗漏了一些重要细节
- 4分：答案较为完整，仅有少量细节遗漏
- 5分：答案全面、完整地回答了问题的所有方面

请严格按照以下JSON格式输出，不要添加任何其他内容：
{{"relevance_score": <1-5>, "relevance_reason": "<理由>", "factual_consistency_score": <0-5>, "factual_consistency_reason": "<理由>", "completeness_score": <1-5>, "completeness_reason": "<理由>"}}"""


def call_llm(
    llm_service: Dict[str, Any],
    question: str,
    answer: str,
    candidate_docs: List[Dict[str, Any]],
    doc_chunk_field: str = "content",
) -> str:
    """Call LLM service for evaluation.

    Args:
        llm_service: LLM service configuration.
        question: The original user question.
        answer: The generated answer to evaluate.
        candidate_docs: Reference documents.
        doc_chunk_field: Field name in each doc that holds the text content.

    Returns:
        str: Raw LLM response text.

    Raises:
        Exception: If LLM call fails.
    """
    base_url = llm_service.get("base_url", "").rstrip("/")
    headers = {
        "Authorization": f"Bearer {llm_service.get('api_key', '')}",
        "Content-Type": "application/json",
    }

    system_prompt = (
        "你是一名专业的答案质量评估专家。你的任务是对给定答案进行多维度质量评估，"
        "严格按照指定JSON格式输出评分结果。不要输出任何JSON以外的内容。"
    )
    user_prompt = build_evaluation_prompt(question, answer, candidate_docs, doc_chunk_field)

    payload = {
        "model": llm_service.get("model_name", ""),
        "messages": [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt},
        ],
        "temperature": 0.1,
    }

    response = requests.post(
        url=base_url,
        headers=headers,
        json=payload,
        timeout=60,
    )
    if response.status_code != 200:
        raise RuntimeError(f"LLM service returned status {response.status_code}: {response.text}")

    data = response.json()
    return data["choices"][0]["message"]["content"].strip()


def parse_llm_response(raw_text: str) -> Optional[Dict[str, Any]]:
    """Parse LLM response text into structured evaluation result.

    Handles: plain JSON, JSON in markdown code blocks, JSON embedded in surrounding text.

    Args:
        raw_text: Raw LLM output text.

    Returns:
        Parsed dict with all required score keys, or None if parsing fails.
    """
    cleaned = raw_text.strip()

    # Try extracting from markdown code block
    fence_match = re.search(r"```(?:json)?\s*(\{.*\})\s*```", cleaned, re.DOTALL)
    if fence_match:
        cleaned = fence_match.group(1).strip()

    # Try direct parse
    try:
        parsed = json.loads(cleaned)
        if isinstance(parsed, dict):
            return _validate_and_clamp(parsed)
    except (json.JSONDecodeError, ValueError):
        pass

    # Try extracting JSON object from surrounding text
    start = cleaned.find("{")
    end = cleaned.rfind("}")
    if start >= 0 and end > start:
        try:
            parsed = json.loads(cleaned[start : end + 1])
            if isinstance(parsed, dict):
                return _validate_and_clamp(parsed)
        except (json.JSONDecodeError, ValueError):
            pass

    return None


def _validate_and_clamp(parsed: Dict[str, Any]) -> Optional[Dict[str, Any]]:
    """Validate parsed result has all required keys and clamp scores.

    factual_consistency_score allows 0 (means "no reference docs, cannot evaluate").
    All other scores are clamped to [1, 5].

    Args:
        parsed: Parsed JSON dict from LLM.

    Returns:
        Validated dict with clamped scores, or None if required keys are missing.
    """
    missing = REQUIRED_SCORE_KEYS - set(parsed.keys())
    if missing:
        logger.warning("LLM response missing required keys: %s", missing)
        return None

    # Clamp scores to valid range.
    # factual_consistency_score allows 0 (means "no reference docs, cannot evaluate").
    # All other scores are clamped to [1, 5].
    for score_key in ("relevance_score", "factual_consistency_score", "completeness_score"):
        value = parsed[score_key]
        if not isinstance(value, (int, float)):
            try:
                value = int(value)
            except (ValueError, TypeError):
                logger.warning("Invalid score value for %s: %s", score_key, value)
                return None
        min_val = 0 if score_key == "factual_consistency_score" else 1
        if value < min_val:
            logger.warning("Score %s=%s clamped to %d", score_key, value, min_val)
            value = min_val
        elif value > 5:
            logger.warning("Score %s=%s clamped to 5", score_key, value)
            value = 5
        parsed[score_key] = int(value)

    return parsed


def evaluate_answer(
    question: str,
    answer: str,
    candidate_docs: List[Dict[str, Any]],
    llm_service: Dict[str, Any],
    score_threshold: float = 3.0,
    doc_chunk_field: str = "content",
) -> Dict[str, Any]:
    """Execute the full evaluation pipeline.

    Args:
        question: The original user question.
        answer: The generated answer to evaluate.
        candidate_docs: Reference documents for factual checking.
        llm_service: LLM service configuration.
        score_threshold: Minimum score to pass (default 3.0).
        doc_chunk_field: Field name in each doc that holds the text content.

    Returns:
        Dict with all score fields, overall_score, and is_passed.
        Returns DEFAULT_RESULT on LLM failure.
    """
    try:
        raw_text = call_llm(llm_service, question, answer, candidate_docs, doc_chunk_field)
        parsed = parse_llm_response(raw_text)
        if parsed is None:
            logger.error("Failed to parse LLM response: %s", raw_text[:200])
            return DEFAULT_RESULT.copy()

        # Calculate overall score (always divide by 3, per spec)
        overall = round(
            (parsed["relevance_score"] + parsed["factual_consistency_score"] + parsed["completeness_score"]) / 3,
            1,
        )

        parsed["overall_score"] = overall
        parsed["is_passed"] = overall >= score_threshold
        return parsed

    except Exception:
        logger.exception("evaluate_answer failed")
        return DEFAULT_RESULT.copy()
