# -*- coding: utf-8 -*-

import requests
import json
from typing import List, Dict, Any


class LLMServiceError(Exception):
    pass


def format_prompt(docs: List[Dict[str, str]]) -> str:
    doc_texts = "\n".join([
        f"来源：《{doc.get('source_file', 'unknown')}》\n内容：{doc['content']}"
        for doc in docs
    ])
    return f"以下是检索到的内容片段：\n{doc_texts}\n"


def _build_sse_chunk(base_obj: dict, reference: list) -> str:
    """
    构造一条符合你要求的 SSE JSON：
    data: {...json...}\n
    会在 delta 里自动注入 reference。
    """
    choices = base_obj.get("choices") or []
    if not choices:
        return ""

    delta = choices[0].get("delta") or {}
    # 注入 reference
    delta["reference"] = reference
    choices[0]["delta"] = delta
    base_obj["choices"] = choices

    # 一行一个，后端/前端只要逐行处理即可
    return "data: " + json.dumps(base_obj, ensure_ascii=False) + "\n"


def _stream_sse_response(response: requests.Response, reference: list):
    """
    真正的流式生成器函数：
    逐行读取上游 SSE，
    解析 JSON，注入 reference，再按一行一个 data:... 输出。
    """
    for raw_line in response.iter_lines():
        if not raw_line:
            continue

        line = raw_line.decode().strip()
        if not line:
            continue

        # 只处理 data: 开头的 SSE 行
        if not line.startswith("data:"):
            continue

        json_text = line[5:].strip()

        # 结束标记
        if json_text == "[DONE]":
            yield "data: [DONE]\n"
            break

        try:
            base_obj = json.loads(json_text)
        except Exception:
            # 非 JSON，直接忽略
            continue

        chunk = _build_sse_chunk(base_obj, reference)
        if chunk:
            yield chunk


def call_llm_for_answer(
        llm_cfg: Dict[str, Any],
        query: str,
        candidate_docs: List[Dict[str, Any]],
        stream: bool = False
):
    """
    统一 LLM 调用入口。

    - 非流式：返回 dict（LLM 原始 JSON）
    - 流式：返回生成器（每次 yield 一行 `data: {...}\n` 或 `data: [DONE]\n`）

    注意：本函数内部不包含任何 yield，不会被 Python 视为生成器函数，
    因此非流式调用一定返回普通对象。
    """

    # 非流式时，强制关掉上游的 stream
    if not stream:
        llm_cfg["stream"] = False

    base_url = llm_cfg.get("base_url")
    if not base_url:
        raise LLMServiceError("llm_service.base_url missing")

    url = base_url.rstrip("/") + "/chat/completions"

    headers = {
        "Authorization": "Bearer " + llm_cfg["api_key"],
        "Content-Type": "application/json",
    }

    system_prompt = llm_cfg.get(
        "system_prompt",
        "你是一名银行客服，请基于候选内容为用户问题提供准确、专业的回答。"
    )

    user_prompt = format_prompt(candidate_docs) + f"\n用户问题：{query}"

    payload: Dict[str, Any] = {
        "model": llm_cfg["model_name"],
        "stream": llm_cfg.get("stream", False),
        "messages": [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt},
        ],
        "temperature": llm_cfg.get("temperature", 0.3),
    }

    if llm_cfg.get("is_think"):
        payload["extra"] = {"enable_thoughts": True}

    # ---------- 非流式 ----------
    if not stream:
        # 这里一定用 stream=False，拿完整 body
        response = requests.post(url, json=payload, headers=headers, stream=False)
        if response.status_code != 200:
            raise LLMServiceError(response.text)
        # 直接返回 JSON，供 main.run 解析
        return response.json()

    # ---------- 流式 ----------
    # 上游也是流式输出
    response = requests.post(url, json=payload, headers=headers, stream=True)
    if response.status_code != 200:
        raise LLMServiceError(response.text)

    reference = [d.get("source_file", "") for d in candidate_docs]
    # 返回真正的生成器（注意：这里返回的是 generator 对象，
    # 但 call_llm_for_answer 本身不是生成器函数）
    return _stream_sse_response(response, reference)
