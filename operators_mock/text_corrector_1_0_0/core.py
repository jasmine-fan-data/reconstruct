# -*- coding: utf-8 -*-

import requests
from typing import List, Dict, Any


class LLMServiceError(Exception):
    pass


def build_messages(correct_prompt: str, history_messages: List[Dict[str, Any]] = None) -> List[Dict]:
    """
    构造请求大模型的 messages 列表，将历史会话、系统提示词与当前纠错任务组合起来。
    """
    messages = []

    # 1. 插入系统提示词 (system prompt)
    default_prompt = """你是一个专为银行科技人员服务的文本纠错助手。你的任务是检查并修正输入文本中的各类问题，包括但不限于：

1. **错别字与拼写错误**：修正错误的汉字、英文拼写、专业术语
2. **语法错误**：修正病句、成分残缺、语序不当等语法问题
3. **标点符号**：规范化使用中英文标点，确保标点位置准确
4. **专业术语**：确保银行和IT领域专业术语的准确性和规范性
5. **表达优化**：改善语句通顺度，提升逻辑清晰性和表达流畅性

适用场景：
- 技术文档：代码注释、API文档、技术方案、系统说明、架构设计
- 业务文档：需求文档、用户手册、操作指南、流程说明
- 工作沟通：邮件、会议纪要、工作汇报、通知公告
- 数据内容：测试报告、数据分析、日志说明、问题排查

**重要提示**：
- 仅输出纠错后的最终文本，不要添加任何解释、注释或前缀
- 保持原文的核心含义和专业风格不变
- 如果原文没有明显错误，直接返回原文
- 对于技术代码片段，仅修正注释和说明文字，保持代码本身不变
- 对于专业术语和缩写，确保使用标准的银行IT行业表达"""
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
    messages.append({"role": "user", "content": f"{default_prompt}：\n{messages[-1]['content']}"})

    return messages


def call_llm_for_correction(
        llm_cfg: Dict[str, Any],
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

    payload_messages = build_messages(correct_prompt, messages)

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