# -*- coding: utf-8 -*-

import requests
from typing import List, Dict, Any
from log import logger


class RerankServiceError(Exception):
    """Custom exception for rerank service errors."""
    pass


def call_rerank_api(service_config: Dict[str, str], query: str, docs: List[Dict[str, str]]) -> List[float]:
    """
    Calls SiliconFlow rerank API to score each (query, doc) pair.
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
            "documents": [doc["content"] for doc in docs],  # list of strings
        }

        logger.info(f"Rerank request url={url}, payload={payload}")
        response = requests.post(url, json=payload, headers=headers, timeout=30)

        if response.status_code != 200:
            logger.error(f"Rerank API failed: {response.status_code}, {response.text}")
            raise Exception(f"Rerank request failed: {response.text}")

        resp_json = response.json()

        # This is SiliconFlow Rerank format (not OpenAI-like)
        results = resp_json.get("results", [])
        if not results:
            logger.error("Rerank API returned empty results")
            return []

        # Extract relevance scores sorted by index
        scores = [float(item["relevance_score"]) for item in sorted(results, key=lambda x: x["index"])]
        return scores

    except Exception as e:
        logger.exception("call_rerank_api failed")
        raise e

