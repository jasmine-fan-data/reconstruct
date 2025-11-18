# -*- coding: utf-8 -*-

import requests
from typing import List, Dict, Any
from log import logger


class RerankServiceError(Exception):
    """Custom exception for rerank service errors."""
    pass


def build_query(rewritten_query: str, expanded_queries: List[str], messages: List[Dict[str, str]]) -> str:
    """
    构造用于重排的 query：
    1）若rewritten_query存在，则优先；
    2）否则用expanded_queries第一个；
    3）否则用messages中user的content；
    """
    if rewritten_query:
        return rewritten_query

    if expanded_queries:
        return expanded_queries[0]

    for msg in messages:
        if msg.get("role") == "user" and msg.get("content"):
            return msg["content"]

    raise ValueError("无法从inputs中解析出有效查询(query)")


def call_rerank_api(service_config: Dict[str, str], query: str, docs: List[Dict[str, str]]) -> List[float]:
    """
    调用Rerank服务，对 (query, doc) 做逐对打分
    """
    try:
        url = f"{service_config['base_url'].rstrip('/')}/rerank"
        headers = {
            "Authorization": f"Bearer {service_config['api_key']}",
            "Content-Type": "application/json",
        }

        payload = {
            "model": service_config["model_name"],
            "query": query,
            "documents": [doc["content"] for doc in docs],
        }

        logger.info(f"Rerank request url={url}, payload={payload}")
        response = requests.post(url, json=payload, headers=headers, timeout=30)

        if response.status_code != 200:
            raise RerankServiceError(f"Rerank请求失败: {response.status_code}, {response.text}")

        resp_json = response.json()
        results = resp_json.get("results", [])

        if not results:
            logger.warning("Rerank API响应为空，将返回默认分数0.0")
            return [0.0] * len(docs)

        # 逐索引匹配，取relevance_score
        scores = [float(item["relevance_score"]) for item in sorted(results, key=lambda x: x["index"])]
        return scores

    except Exception as e:
        logger.exception("call_rerank_api 调用出现异常")
        raise e
