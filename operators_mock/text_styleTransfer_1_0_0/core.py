# -*- coding: utf-8 -*-

import requests
from typing import Dict, Any, List


class LLMServiceError(Exception):
    pass


# 兼容项目内log模块和原生logging
try:
    from log import logger
except ImportError:
    import logging

    logger = logging.getLogger(__name__)


def build_messages(
        style_config: str,
        extra_prompt: str,
        input_text: str,
        history_messages: List[Dict[str, Any]] = None
) -> List[Dict]:
    """
    构造请求大模型的 messages 列表，将历史会话、风格设定系统提示词与当前转换任务组合起来。
    """
    messages = []

    # 1. 映射不同风格的转换逻辑提示词
    style_prompt_map = {
        "formal": "将文本转换为正式商务风格，用词严谨、表达专业，符合商务沟通规范",
        "casual": "将文本转换为休闲亲切风格，用词轻松、语气友好，贴近日常口语表达",
        "academic": "将文本转换为学术严谨风格，逻辑清晰、用词规范，符合学术写作要求",
        "simple": "将文本转换为通俗易懂风格，用词简单、表达直白，适合普通大众理解",
        "other": extra_prompt if extra_prompt else "请按照自定义风格要求进行转换"
    }

    # 获取目标风格提示词（如果传入的风格不在字典中，默认使用 other）
    target_style_prompt = style_prompt_map.get(style_config, style_prompt_map["other"])

    # 构造系统提示词
    system_content = (
        "你是一个专业的文本风格转换助手。请根据以下要求对用户输入的文本进行风格转换：\n"
        f"【目标风格】：{target_style_prompt}。\n"
        "要求：在不改变核心原意的前提下调整文本语调和用词，逻辑连贯。请直接输出转换后的完整文本，不要输出任何额外的解释或客套话。"
    )
    messages.append({"role": "system", "content": system_content})

    # 2. 插入历史会话 (提供上下文，以便连贯转换)
    if history_messages:
        for msg in history_messages:
            role = msg.get("role")
            content = msg.get("content")
            if role and content:
                messages.append({"role": role, "content": content})

    # 3. 插入当前用户的文本转换指令
    messages.append({"role": "user", "content": f"请对以下文本进行风格转换：\n{input_text}"})

    return messages


def call_llm_for_style_transfer(
        llm_cfg: Dict[str, Any],
        input_text: str,
        style_config: str,
        extra_prompt: str = "",
        messages: List[Dict[str, Any]] = None
) -> Dict[str, str]:
    """
    真实的文本风格转换 LLM 调用入口（仅支持非流式）。

    :param llm_cfg: 大模型配置（base_url/api_key/model_name等）
    :param input_text: 待风格转换的原始文本
    :param style_config: 目标风格配置（formal/casual/academic/simple/other）
    :param extra_prompt: 自定义提示词（style_config为other时生效）
    :param messages: 历史会话消息
    :return: 包含 transfered_text 的字典，对齐业务约定格式
    """
    # 打印参数日志，便于追踪
    logger.info("=== [Real text_styleTransfer] 收到请求 ===")
    logger.info(f"使用模型: {llm_cfg.get('model_name', '未知模型')}")
    logger.info(f"目标风格: {style_config}")
    logger.info(f"自定义提示词: {extra_prompt if extra_prompt else '无'}")
    logger.info(f"待转换文本长度: {len(input_text)} 字符")
    logger.info(f"历史会话数: {len(messages) if messages else 0}")

    base_url = llm_cfg.get("base_url")
    if not base_url:
        raise LLMServiceError("llm_service.base_url missing")

    url = base_url.rstrip("/")

    headers = {
        "Authorization": "Bearer " + llm_cfg["api_key"],
        "Content-Type": "application/json",
    }

    # 构建带角色的 messages 请求体
    payload_messages = build_messages(style_config, extra_prompt, input_text, messages)

    payload = {
        "model": llm_cfg["model_name"],
        "stream": False,  # 强制关闭流式输出
        "messages": payload_messages,
        # 风格转换需要适中的发散性，0.7~0.8 之间较妥
        "temperature": llm_cfg.get("temperature", 0.7),
    }

    try:
        # 发起非流式请求，设置 60 秒超时防止阻塞
        response = requests.post(url, json=payload, headers=headers, timeout=60)

        if response.status_code != 200:
            raise LLMServiceError(f"LLM 风格转换服务请求失败: {response.status_code} - {response.text}")

        data = response.json()

        # 从返回报文中提取纯文本结果
        transfered_text = data["choices"][0]["message"]["content"]

        logger.info("=== [Real text_styleTransfer] 请求成功 ===")
        # 组装给外层的标准格式字典 (字段名对齐旧的Mock约定 transfered_text)
        return {"transfered_text": transfered_text.strip()}

    except requests.exceptions.RequestException as e:
        logger.error(f"网络请求大模型异常: {e}")
        raise LLMServiceError(f"网络请求大模型失败: {str(e)}")
    except (KeyError, IndexError, ValueError) as e:
        logger.error(f"解析响应异常: {e}")
        raise LLMServiceError(f"大模型返回格式异常，无法解析: {str(e)}")