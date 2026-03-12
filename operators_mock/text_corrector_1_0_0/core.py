# -*- coding: utf-8 -*-

import requests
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


def call_llm_for_correction(
        llm_cfg: Dict[str, Any],
        input_text: str,
        correct_prompt: str,
        messages: List[Dict[str, Any]] = None
) -> Dict[str, str]:
    """
    统一文本纠错 LLM 调用入口（仅支持非流式）。
    """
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
        "stream": False,  # 强制关闭流式输出
        "messages": payload_messages,
        # 文本纠错通常不需要很高的发散性，降低温度以保证准确率
        "temperature": llm_cfg.get("temperature", 0.1),
    }

    try:
        # 发起非流式请求，设置 60 秒超时防止阻塞
        response = requests.post(url, json=payload, headers=headers, timeout=60)

        if response.status_code != 200:
            raise LLMServiceError(f"LLM 服务请求失败: {response.status_code} - {response.text}")

        data = response.json()

        # 从返回报文中提取纯文本答案
        corrected_text = data["choices"][0]["message"]["content"]

        # 组装给外层的标准格式字典
        return {"corrected_text": corrected_text}

    except requests.exceptions.RequestException as e:
        raise LLMServiceError(f"网络请求大模型失败: {str(e)}")
    except (KeyError, IndexError, ValueError) as e:
        raise LLMServiceError(f"大模型返回格式异常，无法解析: {str(e)}")