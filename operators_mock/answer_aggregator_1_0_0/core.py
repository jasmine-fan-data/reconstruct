# -*- coding: utf-8 -*-

import requests
import json
import uuid
from typing import List, Dict, Any


class LLMServiceError(Exception):
    pass


def format_prompt(docs: List[Dict[str, Any]]) -> str:
    """
    根据候选文档构造提示词。
    """
    doc_texts = "\n".join([
        f"文档{idx + 1}（来源：{doc.get('metadata', {}).get('name', 'unknown')}）：\n内容：{doc.get('content', '')}"
        for idx, doc in enumerate(docs)
    ])
    return f"以下是根据用户问题检索到的候选内容：\n{doc_texts}\n"


def _build_sse_chunk(base_obj: dict, delta_content: str = None, reference: list = None,
                     finish_reason: str = None) -> str:
    """
    构建 SSE 格式的响应块。

    Args:
        base_obj: 基础响应对象
        delta_content: 当前块的内容
        reference: 参考文档列表
        finish_reason: 结束原因
    """
    choices = base_obj.get("choices") or []
    if not choices:
        return ""

    # 构建 delta 对象
    delta = {
        "message": "正在总结...",  # 固定字段
        "reference": reference or []  # reference 字段
    }

    # 添加 content 字段（如果有）
    if delta_content is not None:
        delta["content"] = delta_content

    choices[0]["delta"] = delta

    # 设置 finish_reason（如果有）
    if finish_reason:
        choices[0]["finish_reason"] = finish_reason
    elif "finish_reason" not in choices[0]:
        choices[0]["finish_reason"] = None

    base_obj["choices"] = choices

    # 生成 SSE 格式
    return "data: " + json.dumps(base_obj, ensure_ascii=False) + "\n"


def _stream_sse_response(response: requests.Response, base_response_obj: dict, reference: list):
    """
    流式生成器：处理上游的流式响应并注入 reference。
    """

    # 发送第一条消息：带完整 reference 的空消息
    yield _build_sse_chunk(base_response_obj, "", reference)

    first_content_received = False
    chunk_count = 0

    for raw_line in response.iter_lines():
        if not raw_line:
            continue

        line = raw_line.decode().strip()
        if not line:
            continue

        if not line.startswith("data:"):
            continue

        json_text = line[5:].strip()  # 移除 "data: " 前缀
        chunk_count += 1

        # 结束标记
        if json_text == "[DONE]":
            # 发送结束消息
            final_chunk = base_response_obj.copy()
            final_chunk["choices"][0]["delta"] = {}
            final_chunk["choices"][0]["finish_reason"] = "stop"
            yield "data: " + json.dumps(final_chunk, ensure_ascii=False) + "\n"
            yield "data: [DONE]\n"
            break

        try:
            obj = json.loads(json_text)
        except Exception as e:
            continue

        # 处理消息内容
        choices = obj.get("choices") or []
        if not choices:
            continue

        # 获取 delta 内容
        delta = choices[0].get("delta") or {}

        # 提取内容
        content = delta.get("content", "")

        if content:
            if not first_content_received:
                # 如果是第一条实际内容，发送一个空的reference消息作为分隔
                yield _build_sse_chunk(base_response_obj, "", [])
                first_content_received = True

            # 发送内容块（reference 为空数组）
            yield _build_sse_chunk(base_response_obj, content, [])



def call_llm_for_answer(
        llm_cfg: Dict[str, Any],
        query: str,
        candidate_docs: List[Dict[str, Any]],
        stream: bool = False
):
    """
    统一 LLM 调用入口。
    """

    # 关键修改：如果外部传入的配置没有设置stream，但在代码中要求流式，我们强制设置
    if stream:
        # 确保配置中的stream为True
        llm_cfg["stream"] = True
    else:
        # 非流式时，强制关掉上游 stream
        llm_cfg["stream"] = False

    base_url = llm_cfg.get("base_url")
    if not base_url:
        raise LLMServiceError("llm_service.base_url missing")

    url = base_url.rstrip("/")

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
        "stream": llm_cfg.get("stream", False),  # 使用配置中的值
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
            "retriever_from": doc.get("retriever_from"),
            "content_no": doc.get("content_no"),
            "content": doc.get("content", ""),
            "score": doc.get("score"),
            "metadata": doc.get("metadata", {})
        }
        for doc in candidate_docs
    ]

    # 构建基础响应对象（用于所有流式块）
    base_response_obj = {
        "id": str(uuid.uuid4()),  # 生成唯一ID
        "model": llm_cfg["model_name"],
        "choices": [{
            "index": 0,
            "delta": {},
            "finish_reason": None
        }]
    }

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
    try:
        response = requests.post(url, json=payload, headers=headers, stream=True, timeout=30)
        if response.status_code != 200:
            raise LLMServiceError(response.text)

        return _stream_sse_response(response, base_response_obj, reference_list)
    except Exception as e:
        raise