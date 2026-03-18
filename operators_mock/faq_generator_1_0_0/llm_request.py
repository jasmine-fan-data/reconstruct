# -*- coding: utf-8 -*-

from __future__ import annotations

import time
from typing import Any, Dict

import httpx

from log import logger
from response import LLMServiceError


DEFAULT_RETRY_TIMES = 3
DEFAULT_REQUEST_TIMEOUT = 120
RETRY_BACKOFF_BASE = 2


def request_llm_completion(
    llm_service: Dict[str, Any],
    system_prompt: str,
    user_content: str,
    retry_times: int = DEFAULT_RETRY_TIMES,
) -> str:
    """调用兼容 Chat Completions 的 LLM 服务并返回文本内容。"""
    base_url = str(llm_service.get("base_url") or "").strip()
    api_key = str(llm_service.get("api_key") or "").strip()
    model_name = str(llm_service.get("model_name") or "").strip()
    if not base_url or not api_key or not model_name:
        raise LLMServiceError("大模型服务调用失败", "llm_service 缺少必要字段 base_url/api_key/model_name")

    temperature = llm_service.get("temperature", 0.1)
    payload = {
        "model": model_name,
        "messages": [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_content},
        ],
        "stream": False,
        "temperature": temperature,
    }

    logger.info(
        "faq_generator LLM 调用开始: "
        f"url={base_url}, model={model_name}, retry_times={retry_times}, "
        f"sys_prompt_len={len(system_prompt or '')}, user_content_len={len(user_content or '')}"
    )

    last_error: Exception | None = None
    for attempt in range(1, retry_times + 1):
        if attempt > 1:
            backoff = RETRY_BACKOFF_BASE ** (attempt - 1)
            logger.info(f"faq_generator LLM 第 {attempt} 次重试, 等待 {backoff}s")
            time.sleep(backoff)

        started_at = time.perf_counter()
        try:
            response = httpx.post(
                base_url.rstrip("/"),
                headers={"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"},
                json=payload,
                timeout=DEFAULT_REQUEST_TIMEOUT,
            )
        except Exception as exc:
            last_error = LLMServiceError("大模型服务调用失败", f"第 {attempt} 次请求异常: {exc}")
            logger.warning(f"faq_generator LLM 第 {attempt}/{retry_times} 次请求异常: {exc}")
            if attempt == retry_times:
                raise last_error
            continue

        elapsed = time.perf_counter() - started_at
        if response.status_code != 200:
            last_error = LLMServiceError("大模型服务调用失败", f"第 {attempt} 次响应状态异常: {response.status_code}")
            logger.warning(
                f"faq_generator LLM 第 {attempt}/{retry_times} 次响应非 200, "
                f"status={response.status_code}, 耗时={elapsed:.3f}s"
            )
            if attempt == retry_times:
                raise last_error
            continue

        try:
            data = response.json()
        except Exception as exc:
            last_error = LLMServiceError("大模型服务调用失败", f"第 {attempt} 次响应不是合法 JSON: {exc}")
            logger.warning(f"faq_generator LLM 第 {attempt}/{retry_times} 次响应 JSON 解析失败: {exc}")
            if attempt == retry_times:
                raise last_error
            continue

        try:
            content = data["choices"][0]["message"]["content"]
        except Exception as exc:
            last_error = LLMServiceError("大模型服务调用失败", f"第 {attempt} 次响应结构异常: {exc}")
            logger.warning(f"faq_generator LLM 第 {attempt}/{retry_times} 次响应结构异常: {exc}")
            if attempt == retry_times:
                raise last_error
            continue

        logger.info(f"faq_generator LLM 调用成功: attempt={attempt}, 耗时={elapsed:.3f}s")
        return str(content or "").strip()

    if last_error is not None:
        raise last_error
    raise LLMServiceError("大模型服务调用失败", "未知错误")
