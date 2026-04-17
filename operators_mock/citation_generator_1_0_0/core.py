# -*- coding: utf-8 -*-

from __future__ import annotations

import re
from difflib import SequenceMatcher
from typing import Any

from log import logger

# 上标数字映射（0-9）
SUPERSCRIPT_DIGITS = "⁰¹²³⁴⁵⁶⁷⁸⁹"

SUPPORTED_CITATION_FORMATS = {"bracket_number", "bracket_id", "superscript"}
DEFAULT_SIMILARITY_THRESHOLD = 0.55
DEFAULT_MAX_CITATIONS_PER_SENTENCE = 2


def _normalize_text(text: str) -> str:
    """去除多余空白，统一空格。"""
    return " ".join(text.split())


def _split_into_sentences(text: str) -> list[tuple[str, str]]:
    """
    将文本切分为句子列表。

    Returns:
        [(sentence_text, delimiter), ...]
        其中 delimiter 是句子后的标点或换行符，最后一句可能没有 delimiter。
    """
    pattern = re.compile(r"([^。！？\n]+)([。！？\n]+)?")
    results = []
    for match in pattern.finditer(text):
        sentence = match.group(1).strip()
        delimiter = match.group(2) or ""
        if sentence:
            results.append((sentence, delimiter))
    # 如果没有匹配到任何内容，兜底返回整段
    if not results:
        results.append((text.strip(), ""))
    return results


def _compute_similarity(s1: str, s2: str) -> float:
    """基于 SequenceMatcher 计算两段文本的相似度，范围 [0, 1]。"""
    s1 = _normalize_text(s1)
    s2 = _normalize_text(s2)
    if not s1 or not s2:
        return 0.0

    # 完全包含时直接给最高相似度
    if s1 in s2 or s2 in s1:
        return 1.0

    overall = SequenceMatcher(None, s1, s2).quick_ratio()

    # 将长文本切分为子句，取最大匹配得分，避免短句被长段落稀释
    sub_sentences = [seg.strip() for seg in re.split(r"[。！？\n]+", s2) if seg.strip()]
    max_sub_score = max(
        (SequenceMatcher(None, s1, sub).quick_ratio() for sub in sub_sentences),
        default=0.0,
    )

    return max(overall, max_sub_score)


def _format_citation_markers(indexes: list[int], citation_format: str, doc_ids: list[str] | None = None) -> str:
    """根据引用格式生成标注字符串。"""
    if citation_format == "bracket_number":
        return "".join([f"[{idx}]" for idx in indexes])

    if citation_format == "bracket_id":
        markers = []
        for idx in indexes:
            doc_id = (doc_ids or [])[idx - 1] if doc_ids else str(idx)
            markers.append(f"[{doc_id}]")
        return "".join(markers)

    if citation_format == "superscript":
        markers = []
        for idx in indexes:
            if 1 <= idx <= 9:
                markers.append(SUPERSCRIPT_DIGITS[idx])
            else:
                # 超过 9  fallback 到 bracket_number
                markers.append(f"[{idx}]")
        return "".join(markers)

    return ""


def generate_citations(
    answer: str,
    candidate_docs: list[dict[str, Any]],
    citation_format: str = "bracket_number",
    similarity_threshold: float = DEFAULT_SIMILARITY_THRESHOLD,
    max_citations_per_sentence: int = DEFAULT_MAX_CITATIONS_PER_SENTENCE,
) -> dict[str, Any]:
    """
    基于文本相似度为答案生成引用标注。

    Args:
        answer: 上游生成的答案文本。
        candidate_docs: 候选文档列表，结构与 answer_aggregator 的 candidate_docs 保持一致。
        citation_format: 引用标记格式。
        similarity_threshold: 相似度阈值，低于该值不视为有效引用。
        max_citations_per_sentence: 每句话最多匹配几篇文档。

    Returns:
        {
            "annotated_answer": str,
            "citations": list[dict],
            "references": list[dict],
        }
    """
    if not candidate_docs:
        logger.warning("candidate_docs 为空，直接透传原答案")
        return {
            "annotated_answer": answer,
            "citations": [],
            "references": [],
        }

    sentences = _split_into_sentences(answer)

    ref_index_map: dict[tuple[str, str], int] = {}
    references: list[dict[str, Any]] = []
    citations: list[dict[str, Any]] = []
    annotated_parts: list[str] = []

    # 预提取 doc_id 列表，用于 bracket_id 格式
    doc_id_list: list[str] = []
    for doc in candidate_docs:
        metadata = doc.get("metadata") or {}
        doc_id_list.append(metadata.get("doc_id") or "")

    for sentence, delimiter in sentences:
        matches: list[tuple[float, dict[str, Any]]] = []
        for doc in candidate_docs:
            doc_content = doc.get("content", "")
            score = _compute_similarity(sentence, doc_content)
            if score >= similarity_threshold:
                matches.append((score, doc))

        # 按相似度降序，取前 N
        matches.sort(key=lambda x: x[0], reverse=True)
        top_matches = matches[:max_citations_per_sentence]

        indexes: list[int] = []
        for score, doc in top_matches:
            metadata = doc.get("metadata") or {}
            doc_id = metadata.get("doc_id") or ""
            content_no = doc.get("content_no") or ""
            key = (doc_id, content_no)

            if key not in ref_index_map:
                ref_index_map[key] = len(references) + 1
                references.append(
                    {
                        "index": ref_index_map[key],
                        "doc_id": doc_id,
                        "name": metadata.get("name") or "",
                        "content_no": content_no,
                        "score": doc.get("score", 0.0),
                    }
                )

            idx = ref_index_map[key]
            if idx not in indexes:
                indexes.append(idx)

            citations.append(
                {
                    "citation_index": idx,
                    "doc_id": doc_id,
                    "content_no": content_no,
                    "source_name": metadata.get("name") or "",
                    "matched_snippet": doc.get("content", "")[:200],
                    "score": round(score, 4),
                    "matched_positions": {
                        "answer_start": 0,
                        "answer_end": 0,
                    },
                }
            )

        # 在句子末尾（分隔符前）插入引用标记
        markers = _format_citation_markers(indexes, citation_format, doc_id_list)
        annotated_parts.append(sentence + markers + delimiter)

    annotated_answer = "".join(annotated_parts)

    # 回填 citations 中 matched_positions 的相对位置
    _fill_positions(annotated_answer, citations, sentences)

    return {
        "annotated_answer": annotated_answer,
        "citations": citations,
        "references": references,
    }


def _fill_positions(
    annotated_answer: str,
    citations: list[dict[str, Any]],
    sentences: list[tuple[str, str]],
) -> None:
    """根据句子列表，在 annotated_answer 中定位每个 citation 对应的句子范围。"""
    cursor = 0
    citation_idx_counter = 0
    for sentence, delimiter in sentences:
        # 拼接后的片段在 annotated_answer 中的位置
        # 由于我们是在 sentence 后插入了 markers 再拼 delimiter，
        # 所以需要在 annotated_answer 中按原始 sentence 文本搜索定位
        sent_start = annotated_answer.find(sentence, cursor)
        if sent_start == -1:
            sent_start = cursor
        sent_end = sent_start + len(sentence)

        # 该句子可能产生了多个 citation（如果匹配了多篇文档）
        # 这里简单地把该句子对应的所有未赋值 citation 都赋予同一位置
        while citation_idx_counter < len(citations):
            cit = citations[citation_idx_counter]
            # 当 citation 的 matched_positions 还是默认值 0,0 时填充
            if cit["matched_positions"]["answer_start"] == 0 and cit["matched_positions"]["answer_end"] == 0:
                cit["matched_positions"]["answer_start"] = sent_start
                cit["matched_positions"]["answer_end"] = sent_end
                citation_idx_counter += 1
            else:
                break

        # 跳到该 sentence 在 annotated_answer 中实际结束位置之后
        # 包括 markers 和 delimiter
        next_cursor = annotated_answer.find(delimiter, sent_end) if delimiter else sent_end
        if next_cursor != -1:
            cursor = next_cursor + len(delimiter)
        else:
            cursor = sent_end
