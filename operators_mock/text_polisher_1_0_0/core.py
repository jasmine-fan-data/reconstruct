# -*- coding: utf-8 -*-

import requests
from typing import List, Dict, Any


class LLMServiceError(Exception):
    pass


def build_messages(polish_prompt: str, history_messages: List[Dict[str, Any]] = None) -> List[Dict]:
    """
    构造请求大模型的 messages 列表，将历史会话、系统提示词与当前纠错任务组合起来。
    """
    messages = []

    # 1. 插入系统提示词 (system prompt)
    default_prompt = """你是一个专业的文本润色助手，为银行科技人员提供文本优化服务。

请根据文本类型自动识别并优化：
- 工作汇报：突出成果、量化数据、逻辑清晰
- 技术文档：表述准确、结构完整、术语规范
- 沟通协调：语气得体、重点明确、礼貌专业
- 问题处理：事实准确、责任清晰、解决方案明确
- 会议纪要：要点突出、决议清晰、责任到人
- 代码注释：简洁明了、逻辑清晰、便于维护
- 知识分享：深入浅出、实例丰富、易于理解
- 需求描述：业务清晰、功能完整、边界明确

优化原则：
1. 保持原意不变，仅优化表达方式
2. 使用专业、规范的术语
3. 保持逻辑清晰、结构合理
4. 根据场景调整语气（正式/简洁/友好等）

直接输出润色后的结果，不要添加解释说明。"""
    system_content = polish_prompt if polish_prompt else default_prompt
    messages.append({"role": "system", "content": system_content})

    # 2. 插入历史会话 (如果存在多轮对话，用于提供上下文)
    if history_messages:
        for msg in history_messages:
            role = msg.get("role")
            content = msg.get("content")
            if role and content:
                messages.append({"role": role, "content": content})

    # 3. 插入当前用户的润色任务指令
    messages.append({"role": "user", "content": f"{default_prompt}：\n{messages[-1]['content']}"})

    return messages


def call_llm_for_polish(
        llm_cfg: Dict[str, Any],
        polish_prompt: str,
        messages: List[Dict[str, Any]] = None
) -> Dict[str, str]:
    """
    统一文本润色 LLM 调用入口（仅支持非流式）。
    """
    base_url = llm_cfg.get("base_url")
    if not base_url:
        raise LLMServiceError("llm_service.base_url missing")

    url = base_url.rstrip("/")

    headers = {
        "Authorization": "Bearer " + llm_cfg["api_key"],
        "Content-Type": "application/json",
    }

    payload_messages = build_messages(polish_prompt, messages)

    payload = {
        "model": llm_cfg["model_name"],
        "stream": False,  # 强制关闭流式输出
        "messages": payload_messages,
        # 文本润色需要较高的发散性
        "temperature": llm_cfg.get("temperature", 1),
    }

    try:
        # 发起非流式请求，设置 60 秒超时防止阻塞
        response = requests.post(url, json=payload, headers=headers, timeout=60)

        if response.status_code != 200:
            raise LLMServiceError(f"LLM 服务请求失败: {response.status_code} - {response.text}")

        data = response.json()

        # 从返回报文中提取纯文本答案
        polished_text = data["choices"][0]["message"]["content"]

        # 组装给外层的标准格式字典
        return {"polished_text": polished_text}

    except requests.exceptions.RequestException as e:
        raise LLMServiceError(f"网络请求大模型失败: {str(e)}")
    except (KeyError, IndexError, ValueError) as e:
        raise LLMServiceError(f"大模型返回格式异常，无法解析: {str(e)}")