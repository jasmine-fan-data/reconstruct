from __future__ import annotations
from typing import Dict, Any
from loguru import logger

from app.utils.http_client import post_json


async def call_operator(
    endpoint: str,
    inputs: Dict[str, Any],
    timeout_ms: int,
    retry_times: int,
) -> Dict[str, Any]:
    """Call operator HTTP endpoint.

    Expected operator response format:
    {
      "code": 200,
      "message": "ok",
      "data": {
        "outputs": {
          ...
        }
      }
    }
    """
    payload = {"inputs": inputs}
    logger.info("calling operator endpoint=%s, inputs=%s", endpoint, inputs)
    result = await post_json(
        endpoint,
        json_data=payload,
        timeout=timeout_ms / 1000.0,
        retry=retry_times,
    )
    if not isinstance(result, dict):
        raise ValueError("invalid operator response type")
    if result.get("code", 200) != 200:
        raise ValueError(f"operator error: {result}")
    data = result.get("data") or {}
    outputs = data.get("outputs") or {}
    if not isinstance(outputs, dict):
        raise ValueError("operator outputs must be dict")
    return outputs
