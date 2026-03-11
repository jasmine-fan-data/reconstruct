# -*- coding: utf-8 -*-

import requests
import json
import uuid
from typing import List, Dict, Any


class LLMServiceError(Exception):
    pass


def build_messages(correct_prompt: str, input_text: str, history_messages: List[Dict[str, Any]] = None) -> List[Dict]:
    """
    构造请求大模型的 messages 列表，将历史会话、系统提示词与当前纠错任务组合起来。
    """
    messages = []

    # 1. 插入系统提示词 (system prompt)
    default_prompt = "你是一个专业的文本润色与纠错助手。请检查输入文本中的错别字、语法错误和标点问题，并直接输出纠错后的文本，不需要任何解释。"
    system_content = correct_prompt if correct_prompt else default_prompt
    messages.append({"role": "system", "content": system_content})

    # 2. 插入历史会话 (如果存在多轮对话，用于提供上下文)
    if history_messages:
        for msg in history_messages:
            role = msg.get("role")
            content = msg.get("content")
            if role and content:
                messages.append({"role": role, "content": content})

    # 3. 插入当前用户的纠错任务指令
    messages.append({"role": "user", "content": f"请对以下文本进行纠错：\n{input_text}"})

    return messages


def _build_sse_chunk(base_obj: dict, delta_content: str = None, finish_reason: str = None) -> str:
    """
    构建标准 SSE (Server-Sent Events) 格式的响应块。

    Args:
        base_obj: 基础响应对象
        delta_content: 当前块的内容
        finish_reason: 结束原因
    """
    choices = base_obj.get("choices") or []
    if not choices:
        return ""

    # 构建 delta 对象
    delta = {}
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


def _stream_sse_response(response: requests.Response, base_response_obj: dict):
    """
    流式生成器：处理上游大模型的流式响应并透传。
    """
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
            # 发送结束消息
            final_chunk = base_response_obj.copy()
            final_chunk["choices"][0]["delta"] = {}
            final_chunk["choices"][0]["finish_reason"] = "stop"
            yield "data: " + json.dumps(final_chunk, ensure_ascii=False) + "\n"
            yield "data: [DONE]\n"
            break

        try:
            obj = json.loads(json_text)
        except Exception:
            continue

        # 处理消息内容
        choices = obj.get("choices") or []
        if not choices:
            continue

        # 获取 delta 内容
        delta = choices[0].get("delta") or {}
        content = delta.get("content", "")

        if content:
            # 发送内容块
            yield _build_sse_chunk(base_response_obj, content)


def call_llm_for_correction(
        llm_cfg: Dict[str, Any],
        input_text: str,
        correct_prompt: str,
        messages: List[Dict[str, Any]] = None,
        stream: bool = False
):
    """
    统一文本纠错 LLM 调用入口。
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

    payload_messages = build_messages(correct_prompt, input_text, messages)

    payload = {
        "model": llm_cfg["model_name"],
        "stream": llm_cfg.get("stream", False),
        "messages": payload_messages,
        # 文本纠错通常不需要很高的发散性，降低温度以保证准确率
        "temperature": llm_cfg.get("temperature", 0.1),
    }

    # 构建基础响应对象（用于所有流式块）
    base_response_obj = {
        "id": f"chatcmpl-{uuid.uuid4().hex[:12]}",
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
            raise LLMServiceError(f"LLM 服务请求失败: {response.status_code} - {response.text}")

        data = response.json()

        try:
            # 从返回报文中提取纯文本答案
            corrected_text = data["choices"][0]["message"]["content"]
            # 组装给 main.py 的标准格式字典
            return {"corrected_text": corrected_text}
        except (KeyError, IndexError) as e:
            raise LLMServiceError(f"大模型返回格式异常，无法解析: {str(e)}")

    # ---------- 流式 ----------
    try:
        response = requests.post(url, json=payload, headers=headers, stream=True, timeout=30)
        if response.status_code != 200:
            raise LLMServiceError(f"LLM 服务请求失败: {response.status_code} - {response.text}")

        return _stream_sse_response(response, base_response_obj)
    except Exception as e:
        raise LLMServiceError(f"调用流式接口发生异常: {str(e)}")