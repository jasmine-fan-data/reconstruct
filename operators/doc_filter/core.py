# -*- coding: utf-8 -*-

import re
from typing import List, Dict, Any
from log import logger


class FilterServiceError(Exception):
    """Custom exception for filter service errors."""
    pass


def relevance_filter(candidate_docs: List[Dict[str, Any]], query: str) -> List[Dict[str, Any]]:
    """
    Relaxed relevance filter: retains docs that contain any of the query keywords.
    If no doc matches, retains all (to prevent over-filtering).
    """
    if not query.strip():
        return candidate_docs

    keywords = set(re.findall(r'\w+', query.lower()))
    filtered_docs = [doc for doc in candidate_docs if any(kw in doc["content"].lower() for kw in keywords)]

    if not filtered_docs:
        logger.warning("No relevance match found, fallback to original docs.")
        return candidate_docs

    return filtered_docs


def compliance_filter(candidate_docs: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """
    Compliance filtering: remove only clearly unsafe content.
    """
    sensitive_keywords = [
        "密码万能",    # 明显诈骗词
        "解锁教程",    # 暗示非法破解
    ]
    pattern = re.compile("|".join(map(re.escape, sensitive_keywords)), re.IGNORECASE)

    filtered_docs = []
    for doc in candidate_docs:
        if pattern.search(doc["content"]):
            logger.warning(f"Compliance filter dropped: {doc.get('doc_id', 'unknown')}")
        else:
            filtered_docs.append(doc)

    return filtered_docs


def apply_filters(candidate_docs: List[Dict[str, Any]], filter_types: List[str], query: str) -> List[Dict[str, Any]]:
    """
    Applies filters based on specified types.
    """
    filtered_docs = candidate_docs

    if "relevance" in filter_types:
        filtered_docs = relevance_filter(filtered_docs, query)

    if "compliance" in filter_types:
        filtered_docs = compliance_filter(filtered_docs)

    return filtered_docs
