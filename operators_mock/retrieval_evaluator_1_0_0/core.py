# -*- coding: utf-8 -*-

from difflib import SequenceMatcher
from typing import Any, Dict, List, Tuple

# 内置分层阈值。
GAP_RATIO_THRESHOLD = 0.25
HEAD_RATIO_THRESHOLD = 0.3
MIN_SCORE_RANGE = 1e-6


def _extract_scores(
    candidate_docs: List[Dict[str, Any]],
    doc_score_field: str,
    doc_chunk_field: str,
    question: str,
) -> List[float]:
    """Extract or estimate relevance scores for each document.

    Priority:
        1. Use doc_score_field value if present and numeric.
        2. Fall back to SequenceMatcher similarity between question and doc_chunk_field text.
        3. If both fields missing, score = 0.0.

    Args:
        candidate_docs: List of document dicts.
        doc_score_field: Field name for the document score.
        doc_chunk_field: Field name for the document text content.
        question: User question (for similarity estimation).

    Returns:
        List of float scores, one per document.
    """
    scores: List[float] = []
    for doc in candidate_docs:
        # Try score field first
        raw_score = doc.get(doc_score_field)
        if raw_score is not None:
            try:
                score = float(raw_score)
                scores.append(score)
                continue
            except (ValueError, TypeError):
                pass

        # Fall back to SequenceMatcher
        text = doc.get(doc_chunk_field, "")
        if text and question:
            similarity = SequenceMatcher(None, question, str(text)).ratio()
            scores.append(similarity)
        else:
            scores.append(0.0)

    return scores


def _compute_stratification(scores: List[float]) -> Tuple[str, str, int, float]:
    """Apply adaptive quality stratification to determine if retrieval is sufficient.

    Args:
        scores: List of document scores.

    Returns:
        Tuple of (action, reason, quality_doc_count, score_gap_ratio).
    """
    if not scores:
        return "fallback", "无召回结果", 0, 0.0

    if len(scores) == 1:
        return "proceed", "单篇文档，跳过分层判定", 1, 0.0

    sorted_scores = sorted(scores, reverse=True)
    score_range = sorted_scores[0] - sorted_scores[-1]

    if score_range < MIN_SCORE_RANGE:
        return "retry", "分数无差异，无法区分质量", 0, 0.0

    # Compute gaps between adjacent scores
    gaps = [sorted_scores[i] - sorted_scores[i + 1] for i in range(len(sorted_scores) - 1)]
    max_gap = max(gaps)
    max_gap_idx = gaps.index(max_gap)
    score_gap_ratio = max_gap / score_range

    if score_gap_ratio < GAP_RATIO_THRESHOLD:
        return "retry", "分数分布平滑，无明确高质量头部", 0, score_gap_ratio

    head_ratio = (max_gap_idx + 1) / len(sorted_scores)
    if head_ratio < HEAD_RATIO_THRESHOLD:
        return "retry", "高质量头部占比过低", max_gap_idx + 1, score_gap_ratio

    quality_doc_count = max_gap_idx + 1
    return (
        "proceed",
        f"检测到 {quality_doc_count} 篇头部高质量文档",
        quality_doc_count,
        score_gap_ratio,
    )


def evaluate_retrieval(
    question: str,
    candidate_docs: List[Dict[str, Any]],
    min_docs: int,
    doc_score_field: str,
    doc_chunk_field: str,
    min_top_score: float = 0.3,
) -> Dict[str, Any]:
    """执行检索质量评估。

    Args:
        question: 用户原始问题。
        candidate_docs: 候选文档列表。
        min_docs: 最少召回文档数。
        doc_score_field: 文档分数字段名。
        doc_chunk_field: 文档文本字段名。
        min_top_score: 最高分最低阈值，低于该值判定为重试。

    Returns:
        检索评估结果。
    """
    doc_count = len(candidate_docs)

    # Step 1: Hard failure
    if doc_count == 0:
        return {
            "is_sufficient": False,
            "action": "fallback",
            "reason": "无召回结果",
            "doc_count": 0,
            "quality_doc_count": 0,
            "max_score": 0.0,
            "avg_score": 0.0,
            "score_gap_ratio": 0.0,
        }

    # Step 2: Quantity check
    if doc_count < min_docs:
        scores = _extract_scores(candidate_docs, doc_score_field, doc_chunk_field, question)
        max_score = max(scores) if scores else 0.0
        avg_score = sum(scores) / len(scores) if scores else 0.0
        return {
            "is_sufficient": False,
            "action": "retry",
            "reason": "召回数量不足",
            "doc_count": doc_count,
            "quality_doc_count": 0,
            "max_score": max_score,
            "avg_score": avg_score,
            "score_gap_ratio": 0.0,
        }

    # Step 3 & 4: Extract scores and stratify
    scores = _extract_scores(candidate_docs, doc_score_field, doc_chunk_field, question)
    max_score = max(scores) if scores else 0.0
    avg_score = sum(scores) / len(scores) if scores else 0.0

    if max_score < min_top_score:
        return {
            "is_sufficient": False,
            "action": "retry",
            "reason": f"最高分低于阈值 {min_top_score}",
            "doc_count": doc_count,
            "quality_doc_count": 0,
            "max_score": max_score,
            "avg_score": avg_score,
            "score_gap_ratio": 0.0,
        }

    action, reason, quality_doc_count, score_gap_ratio = _compute_stratification(scores)

    return {
        "is_sufficient": action == "proceed",
        "action": action,
        "reason": reason,
        "doc_count": doc_count,
        "quality_doc_count": quality_doc_count,
        "max_score": max_score,
        "avg_score": avg_score,
        "score_gap_ratio": score_gap_ratio,
    }
