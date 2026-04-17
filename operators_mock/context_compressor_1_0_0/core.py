# operators_mock/context_compressor_1_0_0/core.py
# -*- coding: utf-8 -*-
"""context_compressor 核心策略实现。"""

from __future__ import annotations

import json
import re
import urllib.error
import urllib.request
from typing import Dict, List, Tuple

from prompts import EXTRACT_KEY_PROMPT, SUMMARIZE_PROMPT


TOKEN_PATTERN = re.compile(r"[\u4e00-\u9fff]|[A-Za-z0-9_]+|[^\s]")
MIN_HISTORY_TOKENS_FOR_LLM = 200
MAX_HISTORY_TOKENS_FOR_LLM = 2000


def _estimate_tokens(text: str) -> int:
    """估算文本 token 数。

    规则：
    - 中文字符 ≈ 1 token
    - 英文、数字、下划线连续串 ≈ 1 token
    - 其他非空白字符 ≈ 1 token
    """
    if not text:
        return 0
    return len(TOKEN_PATTERN.findall(str(text)))


def _messages_tokens(messages: List[Dict[str, str]]) -> int:
    """计算 messages 数组的总 token 数。"""
    total = 0
    for msg in messages:
        total += _estimate_tokens(msg.get("content", ""))
    return total


def _fit_system_messages(messages: List[Dict[str, str]], max_tokens: int) -> List[Dict[str, str]]:
    """裁剪开头的 system 消息，确保其总 token 数不超过上限。"""
    if max_tokens <= 0:
        return []

    kept_messages: List[Dict[str, str]] = []
    current_tokens = 0
    for msg in messages:
        content = msg.get("content", "")
        msg_tokens = _estimate_tokens(content)
        if current_tokens + msg_tokens <= max_tokens:
            kept_messages.append(msg)
            current_tokens += msg_tokens
            continue

        available = max_tokens - current_tokens
        if available > 0 and content:
            truncated = _truncate_text(content, available)
            if truncated:
                kept_messages.append({"role": msg.get("role", "system"), "content": truncated})
        break

    return kept_messages


def truncate_strategy(messages: List[Dict[str, str]], max_tokens: int) -> List[Dict[str, str]]:
    """纯规则截断策略：从末尾向前保留消息，优先保留 system 消息。

    Args:
        messages: OpenAI 标准格式消息数组。
        max_tokens: 最大目标 token 数。

    Returns:
        截断后的消息数组。
    """
    if not messages:
        return []

    # 分离开头的 system 消息
    system_messages = []
    non_system_messages = []
    for msg in messages:
        if msg.get("role") == "system" and not non_system_messages:
            system_messages.append(msg)
        else:
            non_system_messages.append(msg)

    result = _fit_system_messages(system_messages, max_tokens)
    current_tokens = _messages_tokens(result)
    if current_tokens >= max_tokens:
        return result

    # 从非 system 消息末尾向前遍历
    kept = []
    for msg in reversed(non_system_messages):
        msg_tokens = _estimate_tokens(msg.get("content", ""))
        if current_tokens + msg_tokens <= max_tokens:
            kept.insert(0, msg)
            current_tokens += msg_tokens
        else:
            # 尝试对这条消息本身做截断
            content = msg.get("content", "")
            available = max_tokens - current_tokens
            if available > 0 and content:
                truncated = _truncate_text(content, available)
                if truncated:
                    kept.insert(0, {"role": msg.get("role", "user"), "content": truncated})
                    current_tokens += _estimate_tokens(truncated)
            break

    result.extend(kept)
    return result


def _truncate_text(text: str, max_tokens: int) -> str:
    """从末尾截断文本，使其估算 token 数不超过 max_tokens。

    采用与 _estimate_tokens 一致的估算规则：
    中文字符 ≈ 1 token，英文/数字连续串 ≈ 1 token，其它非空白字符 ≈ 1 token。
    """
    if max_tokens <= 0:
        return ""

    text = str(text)
    end = 0
    current = 0
    for match in TOKEN_PATTERN.finditer(text):
        current += 1
        if current > max_tokens:
            break
        end = match.end()

    return text[:end]


def _build_history_text(messages: List[Dict[str, str]]) -> str:
    """将 messages 数组拼接为 LLM 可读的对话历史文本。"""
    lines = []
    for msg in messages:
        role = msg.get("role", "user")
        content = msg.get("content", "")
        role_display = {"user": "用户", "assistant": "助手", "system": "系统"}.get(role, role)
        lines.append(f"{role_display}: {content}")
    return "\n".join(lines)


def _call_llm(prompt: str, llm_service: Dict[str, str]) -> str:
    """调用 LLM 服务获取文本结果。

    Args:
        prompt: 输入 Prompt。
        llm_service: 包含 base_url, api_key, model_name 的字典。

    Returns:
        LLM 返回的文本内容。

    Raises:
        Exception: HTTP 错误或响应解析失败。
    """
    base_url = llm_service["base_url"]
    api_key = llm_service["api_key"]
    model_name = llm_service["model_name"]

    payload = {
        "model": model_name,
        "messages": [{"role": "user", "content": prompt}],
        "temperature": 0.1,
        "max_tokens": 2048,
    }

    headers = {
        "Content-Type": "application/json",
        "Authorization": f"Bearer {api_key}",
    }

    data = json.dumps(payload, ensure_ascii=False).encode("utf-8")
    req = urllib.request.Request(base_url, data=data, headers=headers, method="POST")

    try:
        with urllib.request.urlopen(req, timeout=60) as resp:
            result = json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        error_body = exc.read().decode("utf-8", errors="replace")
        raise ValueError(f"LLM 请求失败，状态码 {exc.code}: {error_body}") from exc

    choices = result.get("choices", [])
    if not choices:
        raise ValueError(f"LLM 响应缺少 choices: {result}")

    content = choices[0].get("message", {}).get("content", "")
    return content.strip()


def _limit_history_for_llm(messages: List[Dict[str, str]], max_tokens: int) -> List[Dict[str, str]]:
    """在调用 LLM 前限制历史规模，避免历史过长时先在上游超限。"""
    history_budget = max(MIN_HISTORY_TOKENS_FOR_LLM, min(MAX_HISTORY_TOKENS_FOR_LLM, max_tokens * 4))
    if _messages_tokens(messages) <= history_budget:
        return messages
    return truncate_strategy(messages, history_budget)


def summarize_strategy(
    messages: List[Dict[str, str]], max_tokens: int, llm_service: Dict[str, str], reserve_turns: int = 1
) -> Tuple[List[Dict[str, str]], str]:
    """摘要压缩策略：保留最近 reserve_turns 轮，将更早历史摘要为 system message。

    Args:
        messages: OpenAI 标准格式消息数组。
        max_tokens: 最大目标 token 数（用于 truncate 兜底）。
        llm_service: LLM 服务配置。
        reserve_turns: 保留的最近对话轮次数。

    Returns:
        压缩后的消息数组。
    """
    if not messages:
        return [], "summarize"

    # 计算轮次：从末尾向前数 user+assistant 对
    reserved, history = _split_messages(messages, reserve_turns)

    if not history:
        return truncate_strategy(messages, max_tokens), "truncate"

    history = _limit_history_for_llm(history, max_tokens)
    if not history:
        return truncate_strategy(messages, max_tokens), "truncate"

    history_text = _build_history_text(history)
    prompt = SUMMARIZE_PROMPT.format(history_text=history_text)
    summary = _call_llm(prompt, llm_service)

    # 合并原有 system 消息
    original_system_parts = [msg["content"] for msg in messages if msg.get("role") == "system"]
    system_content = "前置对话摘要：" + summary
    if original_system_parts:
        system_content = "\n".join(original_system_parts) + "\n" + system_content

    result = [{"role": "system", "content": system_content}]
    result.extend(reserved)
    return truncate_strategy(result, max_tokens), "summarize"


def extract_key_strategy(
    messages: List[Dict[str, str]], max_tokens: int, llm_service: Dict[str, str], reserve_turns: int = 1
) -> Tuple[List[Dict[str, str]], str]:
    """关键信息提取策略：保留最近 reserve_turns 轮，将更早历史提取为 system message。

    Args:
        messages: OpenAI 标准格式消息数组。
        max_tokens: 最大目标 token 数（用于 truncate 兜底）。
        llm_service: LLM 服务配置。
        reserve_turns: 保留的最近对话轮次数。

    Returns:
        压缩后的消息数组。
    """
    if not messages:
        return [], "extract_key"

    reserved, history = _split_messages(messages, reserve_turns)

    if not history:
        return truncate_strategy(messages, max_tokens), "truncate"

    history = _limit_history_for_llm(history, max_tokens)
    if not history:
        return truncate_strategy(messages, max_tokens), "truncate"

    history_text = _build_history_text(history)
    prompt = EXTRACT_KEY_PROMPT.format(history_text=history_text)
    key_info = _call_llm(prompt, llm_service)

    original_system_parts = [msg["content"] for msg in messages if msg.get("role") == "system"]
    system_content = "已提取的关键信息：" + key_info
    if original_system_parts:
        system_content = "\n".join(original_system_parts) + "\n" + system_content

    result = [{"role": "system", "content": system_content}]
    result.extend(reserved)
    return truncate_strategy(result, max_tokens), "extract_key"


def _split_messages(
    messages: List[Dict[str, str]], reserve_turns: int
) -> tuple[List[Dict[str, str]], List[Dict[str, str]]]:
    """将 messages 拆分为保留部分和历史部分。

    从末尾向前数，每遇到一个 user 角色计为一轮，该 user 及其之后
    的所有非 system 消息作为保留部分。其余消息（包括 system 和更早
    的对话）作为历史部分。若末尾只有 user 而无对应 assistant，也
    会保留该 user 消息。

    Returns:
        (reserved_messages, history_messages)
    """
    if reserve_turns <= 0:
        return [], list(messages)

    non_system_indices = [i for i, msg in enumerate(messages) if msg.get("role") != "system"]

    turns = 0
    reserved_count = 0
    for i in range(len(non_system_indices) - 1, -1, -1):
        if messages[non_system_indices[i]].get("role") == "user":
            turns += 1
        if turns == reserve_turns:
            reserved_count = len(non_system_indices) - i
            break
    else:
        # 不够 reserve_turns 轮，全部保留
        reserved_count = len(non_system_indices)

    reserved_idx_set = set(non_system_indices[-reserved_count:]) if reserved_count > 0 else set()
    reserved = [messages[i] for i in range(len(messages)) if i in reserved_idx_set]
    history = [messages[i] for i in range(len(messages)) if i not in reserved_idx_set]
    return reserved, history
