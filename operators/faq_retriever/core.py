# -*- coding: utf-8 -*-

import numpy as np
import requests
from typing import List, Dict, Any
from log import logger

# 模拟 FAQ 数据
_FAQ_DATA = [
    {
        "doc_id": "doc_3421",
        "question": "银行卡密码忘了怎么办？",
        "answer": "请携带身份证前往任意营业网点办理密码重置。",
        "source_file": "",
        "corpus": ""
    },
    {
        "doc_id": "doc_1187",
        "question": "银行卡密码记不清了怎么办？",
        "answer": "银行卡密码可通过手机银行安全中心进行重置。",
        "source_file": "",
        "corpus": ""
    },
    {
        "doc_id": "doc_2095",
        "question": "银行卡密码忘了咋办？",
        "answer": "忘记银行卡密码时，可前往柜台办理重置手续。",
        "source_file": "",
        "corpus": ""
    }
]


def get_embedding(text: str, embedding_service: Dict[str, Any]) -> np.ndarray:
    """
    调用 embedding_service 获取文本向量。

    embedding_service 结构：
    {
        "base_url": "https://api.xxx.com/v1",
        "api_key": "sk-xxxx",
        "model_name": "bge-m3"
    }
    """
    url = embedding_service["base_url"].rstrip("/") + "/embeddings"
    payload = {
        "model": embedding_service["model_name"],
        "input": [text]
    }
    headers = {
        "Authorization": "Bearer " + embedding_service["api_key"],
        "Content-Type": "application/json"
    }

    r = requests.post(url, headers=headers, json=payload, timeout=30)

    if r.status_code != 200:
        logger.error(f"Embedding 请求失败: {r.text}")
        raise Exception(r.text)

    return np.array(r.json()["data"][0]["embedding"])


def cosine_similarity(vec1: np.ndarray, vec2: np.ndarray) -> float:
    return float(np.dot(vec1, vec2) / (np.linalg.norm(vec1) * np.linalg.norm(vec2)))


def build_effective_query(
    rewritten_query: str,
    expanded_queries: List[str],
    messages: List[Dict[str, str]]
) -> str:
    """
    构造最终用于 embedding 的 query，优先级：
    1. rewritten_query
    2. expanded_queries[0]
    3. messages 中最后一条 user 的 content
    """
    if rewritten_query:
        return rewritten_query

    if expanded_queries:
        return expanded_queries[0]

    user_text = ""
    for msg in messages:
        if msg.get("role") == "user":
            user_text = msg.get("content", "")
    if user_text:
        return user_text

    raise ValueError("无法从 inputs 中解析出有效的 query")


def match_faq(
    rewritten_query: str,
    expanded_queries: List[str],
    messages: List[Dict[str, str]],
    embedding_service: Dict[str, Any],
    top_k: int
) -> List[Dict[str, Any]]:
    """
    使用 embedding_service 对本地模拟 FAQ 做语义匹配，返回 candidates 列表。

    返回的每个 candidate 结构：
    {
      "doc_id": "...",
      "source_file": "...",
      "content": "问题：xxx，答案：xxx",
      "corpus": "",
      "score": 0.92
    }
    """
    logger.info("开始进行 FAQ 模拟检索（本地数据 + embedding）...")

    # 获取有效 query 文本
    query_text = build_effective_query(rewritten_query, expanded_queries, messages)

    # 聚合 query + expanded_queries 的 embedding（简单平均）
    embeddings = [get_embedding(query_text, embedding_service)]
    for q in expanded_queries:
        embeddings.append(get_embedding(q, embedding_service))

    query_emb = np.mean(embeddings, axis=0)

    candidates: List[Dict[str, Any]] = []
    for item in _FAQ_DATA:
        faq_emb = get_embedding(item["question"], embedding_service)
        score = cosine_similarity(query_emb, faq_emb)

        content = f"问题：{item['question']}答案：{item['answer']}"
        candidates.append(
            {
                "doc_id": item["doc_id"],
                "source_file": item.get("source_file", ""),
                "content": content,
                "corpus": item.get("corpus", ""),
                "score": score,
            }
        )

    # 排序取 top_k
    candidates = sorted(candidates, key=lambda x: x["score"], reverse=True)[:top_k]
    return candidates


def extract_answer_from_content(content: str) -> str:
    """
    从 content 字段中解析出答案部分。
    content 格式类似： "问题：xxx 答案：yyy"
    """
    marker = "答案："
    idx = content.find(marker)
    if idx == -1:
        return content
    return content[idx + len(marker):].strip()
