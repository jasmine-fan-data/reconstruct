# -*- coding: utf-8 -*-

import requests
import json
from typing import List, Dict, Any


class LLMServiceError(Exception):
    pass


def format_prompt(docs: List[Dict[str, str]]) -> str:
    """
    根据候选文档构造提示词。
    """
    doc_texts = "\n".join([
        f"来源：《{doc.get('source_file', 'unknown')}》\n内容：{doc.get('content', '')}"
        for doc in docs
    ])
    return f"以下是根据用户问题检索到的候选内容：\n{doc_texts}\n"


def _build_sse_chunk(base_obj: dict, reference: list) -> str:
    """
    在原始 SSE JSON 上注入 delta.reference，返回一行 SSE 文本：
    data: {...json...}\n
    """
    choices = base_obj.get("choices") or []
    if not choices:
        return ""

    # 确保 delta 字段存在
    delta = choices[0].get("delta") or {}

    # 移除 Qwen 特有的 reasoning_content 字段，保持输出格式纯净
    if "reasoning_content" in delta:
        del delta["reasoning_content"]

    # 只在首条chunk注入reference，后续chunk保持空数组
    delta["reference"] = reference

    choices[0]["delta"] = delta
    base_obj["choices"] = choices

    return "data: " + json.dumps(base_obj, ensure_ascii=False) + "\n"


def _stream_sse_response(response: requests.Response, reference: list):
    """
    流式生成器：
    - 逐行读取上游 SSE
    - 解析 JSON
    - 首条注入完整 reference，后续注入 []
    - 一行一个 `data: {...}\n` 或 `data: [DONE]\n`
    """
    first_chunk = True

    for raw_line in response.iter_lines():
        if not raw_line:
            continue

        line = raw_line.decode().strip()
        if not line:
            continue

        if not line.startswith("data:"):
            continue

        json_text = line[5:].strip()  # 移除 "data: " 前缀

        # 结束标记
        if json_text == "[DONE]":
            yield "data: [DONE]\n"
            break

        try:
            base_obj = json.loads(json_text)
        except Exception:
            # 不是合法 JSON，忽略
            continue

        # 首条带完整 reference，后续统一 []
        if first_chunk:
            ref_for_chunk = reference
            first_chunk = False
        else:
            ref_for_chunk = []

        chunk = _build_sse_chunk(base_obj, ref_for_chunk)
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

    - 非流式：返回一个完整的 OpenAI 风格 JSON（已在 message.reference 中注入参考文档）
    - 流式：返回生成器（每次 yield 一行 `data: {...}\n` 或 `data: [DONE]\n`，
      并在 delta.reference 中注入参考文档，首条非空，后续为空数组）
    """

    # 非流式时，强制关掉上游 stream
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
        "你是一名银行客服，请基于候选内容整合后生成准确、专业的回答。"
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

    # 思维链开关
    if llm_cfg.get("is_think"):
        payload["extra"] = {"enable_thoughts": True}

    # 统一构造 reference 对象列表
    reference_list = [
        {
            "doc_id": d.get("doc_id"),
            "chunk_id": d.get("chunk_id"),
            "index_name": "faq_index_v1",
            "source_file": d.get("source_file", "")
        }
        for d in candidate_docs
    ]

    # ---------- 非流式 ----------
    if not stream:
        response = requests.post(url, json=payload, headers=headers, stream=False)
        if response.status_code != 200:
            raise LLMServiceError(response.text)

        data = response.json()

        choices = data.get("choices") or []
        for ch in choices:
            message = ch.get("message")
            if isinstance(message, dict):
                # 移除非标准字段
                if "reasoning_content" in message:
                    del message["reasoning_content"]
                message["reference"] = reference_list
                ch["message"] = message

        return data

    # ---------- 流式 ----------
    response = requests.post(url, json=payload, headers=headers, stream=True)
    if response.status_code != 200:
        raise LLMServiceError(response.text)

    return _stream_sse_response(response, reference_list)