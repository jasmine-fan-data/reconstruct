# -*- coding: utf-8 -*-

import re
from typing import List, Dict, Any
from .log import logger


class FilterServiceError(Exception):
    pass


def relevance_filter(candidate_docs: List[Dict[str, Any]], query: str) -> List[Dict[str, Any]]:
    """
    基于关键词的简单相关性匹配：
    - 将 query 拆成单词词干（英文）或关键词（中文），
    - 保留含有任意词的文档；
    - 若无匹配，则全部保留（不做过度过滤）。
    """
    if not query.strip():
        logger.info("空查询，跳过相关性过滤")
        return candidate_docs

    # 基于英文分词（如需支持中文可换成 jieba）
    keywords = set(re.findall(r'\w+', query.lower()))
    if not keywords:
        return candidate_docs

    filtered = []
    for doc in candidate_docs:
        content = doc.get("content", "").lower()
        corpus = doc.get("metadata", {}).get("corpus", "").lower()

        # 同时检查内容和上下文
        combined_content = content + " " + corpus
        if any(kw in combined_content for kw in keywords):
            filtered.append(doc)

    if not filtered:
        logger.warning("相关性过滤未命中，回退保留全部文档")
        return candidate_docs

    return filtered


def compliance_filter(candidate_docs: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """
    合规过滤：移除包含敏感内容、诈骗词、违规意图的文档。
    可根据实际需要扩展。
    """
    sensitive_keywords = [
        "密码万能",
        "解锁教程",
        "暴力破解",
        "赌博",
        "涉黄",
    ]
    pattern = re.compile("|".join(map(re.escape, sensitive_keywords)), re.IGNORECASE)

    filtered = []
    for doc in candidate_docs:
        content = doc.get("content", "")
        corpus = doc.get("metadata", {}).get("corpus", "")

        combined_content = content + " " + corpus
        if pattern.search(combined_content):
            logger.warning(f"合规过滤移除文档: {doc.get('content_no', 'unknown')}")
        else:
            filtered.append(doc)

    return filtered


def apply_filters(candidate_docs: List[Dict[str, Any]], filter_types: List[str], query: str) -> List[Dict[str, Any]]:
    """
    按 filter_types 顺序执行多重过滤。
    """
    filtered_docs = candidate_docs

    if "relevance" in filter_types:
        filtered_docs = relevance_filter(filtered_docs, query)

    if "compliance" in filter_types:
        filtered_docs = compliance_filter(filtered_docs)

    return filtered_docs