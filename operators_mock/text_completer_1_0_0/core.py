# -*- coding: utf-8 -*-

import requests
from typing import List, Dict, Any


class LLMServiceError(Exception):
    pass


def build_messages(complete_prompt: str, input_text: str, history_messages: List[Dict[str, Any]] = None) -> List[Dict]:
    """
    构造请求大模型的 messages 列表，将历史会话、系统提示词与当前纠错任务组合起来。
    """
    messages = []

    # 1. 插入系统提示词 (system prompt)
    default_prompt = "你是一个专业的文本补全助手。请根据输入的文本上下文，补全内容使其完整、正式、专业，适合用于公司项目总结汇报，不改变原意且逻辑连贯，直接输出补全后的完整文本。"
    system_content = complete_prompt if complete_prompt else default_prompt
    messages.append({"role": "system", "content": system_content})

    # 2. 插入历史会话 (如果存在多轮对话，用于提供上下文)
    if history_messages:
        for msg in history_messages:
            role = msg.get("role")
            content = msg.get("content")
            if role and content:
                messages.append({"role": role, "content": content})

    # 3. 插入当前用户的补全任务指令
    messages.append({"role": "user", "content": f"请对以下文本进行补全：\n{input_text}"})

    return messages


def call_llm_for_complete(
        llm_cfg: Dict[str, Any],
        input_text: str,
        complete_prompt: str,
        messages: List[Dict[str, Any]] = None
) -> Dict[str, str]:
    """
    统一文本补全 LLM 调用入口（仅支持非流式）。
    """
    base_url = llm_cfg.get("base_url")
    if not base_url:
        raise LLMServiceError("llm_service.base_url missing")

    url = base_url.rstrip("/")

    headers = {
        "Authorization": "Bearer " + llm_cfg["api_key"],
        "Content-Type": "application/json",
    }

    payload_messages = build_messages(complete_prompt, input_text, messages)

    payload = {
        "model": llm_cfg["model_name"],
        "stream": False,  # 强制关闭流式输出
        "messages": payload_messages,
        # 文本补全需要较高的发散性
        "temperature": llm_cfg.get("temperature", 1),
    }

    try:
        # 发起非流式请求，设置 60 秒超时防止阻塞
        response = requests.post(url, json=payload, headers=headers, timeout=60)

        if response.status_code != 200:
            raise LLMServiceError(f"LLM 服务请求失败: {response.status_code} - {response.text}")

        data = response.json()

        # 从返回报文中提取纯文本答案
        completed_text = data["choices"][0]["message"]["content"]

        # 组装给外层的标准格式字典
        return {"completed_text": completed_text}

    except requests.exceptions.RequestException as e:
        raise LLMServiceError(f"网络请求大模型失败: {str(e)}")
    except (KeyError, IndexError, ValueError) as e:
        raise LLMServiceError(f"大模型返回格式异常，无法解析: {str(e)}")