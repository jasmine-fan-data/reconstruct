# -*- coding: utf-8 -*-
"""history_messages_generator 核心逻辑：格式转换、过滤、截断。"""

from __future__ import annotations

import json
from typing import Any, Dict, List

from response import ParamValidationError, ResponseMessage


_SUPPORTED_FORMATS = {"openai", "platform", "custom"}
_VALID_ROLES = {"user", "assistant", "system"}


def _parse_raw_messages(raw_messages: str) -> List[Dict[str, Any]]:
    """将 raw_messages JSON 字符串解析为列表。"""
    if not isinstance(raw_messages, str) or not raw_messages.strip():
        raise ParamValidationError(
            message=ResponseMessage.PARAM_FAIL,
            param_name="raw_messages",
            detail="raw_messages 必须为非空字符串",
        )
    try:
        parsed = json.loads(raw_messages)
    except json.JSONDecodeError as exc:
        raise ParamValidationError(
            message=ResponseMessage.PARAM_FAIL,
            param_name="raw_messages",
            detail=f"raw_messages JSON 解析失败: {exc}",
        ) from exc

    if not isinstance(parsed, list):
        raise ParamValidationError(
            message=ResponseMessage.PARAM_FAIL,
            param_name="raw_messages",
            detail="raw_messages 解析后必须为数组",
        )
    return parsed


def _parse_openai(records: List[Dict[str, Any]]) -> List[Dict[str, str]]:
    """透传 OpenAI 格式，校验必填字段。"""
    messages: List[Dict[str, str]] = []
    for idx, item in enumerate(records):
        if not isinstance(item, dict):
            raise ParamValidationError(
                message=ResponseMessage.PARAM_FAIL,
                param_name=f"raw_messages[{idx}]",
                detail="元素必须为对象",
            )
        if "role" not in item or "content" not in item:
            raise ParamValidationError(
                message=ResponseMessage.PARAM_FAIL,
                param_name=f"raw_messages[{idx}]",
                detail="openai 格式每条记录必须包含 role 和 content",
            )
        messages.append(
            {"role": str(item["role"]), "content": str(item["content"]) if item["content"] is not None else ""}
        )
    return messages


def _parse_platform(records: List[Dict[str, Any]]) -> List[Dict[str, str]]:
    """按创设平台格式解析：query + answer。"""
    messages: List[Dict[str, str]] = []
    for idx, item in enumerate(records):
        if not isinstance(item, dict):
            raise ParamValidationError(
                message=ResponseMessage.PARAM_FAIL,
                param_name=f"raw_messages[{idx}]",
                detail="元素必须为对象",
            )
        query = item.get("query")
        if query is None:
            raise ParamValidationError(
                message=ResponseMessage.PARAM_FAIL,
                param_name=f"raw_messages[{idx}]",
                detail="platform 格式缺少 query 字段",
            )
        answer = item.get("answer", "")
        content = _extract_answer_content(answer)
        messages.append({"role": "user", "content": str(query) if query is not None else ""})
        messages.append({"role": "assistant", "content": content})
    return messages


def _extract_answer_content(answer: Any) -> str:
    """提取 answer 内容：支持纯字符串或含 llm_answer 的 JSON 字符串。"""
    if not isinstance(answer, str) or not answer.strip():
        return str(answer) if answer is not None else ""
    try:
        parsed = json.loads(answer)
        if isinstance(parsed, dict) and "llm_answer" in parsed:
            return str(parsed["llm_answer"])
        # JSON 解析成功但缺少 llm_answer，回退为整条字符串
        return answer
    except json.JSONDecodeError:
        return answer


def _normalize_role_values(role_values: Any) -> Dict[str, str]:
    """将 role_values 统一归一化为字典格式 {"before": "after"}。

    输入：
    - 列表: [{"before": "customer", "after": "user"}, ...]
    """
    if not isinstance(role_values, list):
        raise ParamValidationError(
            message=ResponseMessage.PARAM_FAIL,
            param_name="field_mapping.role_values",
            detail="role_values 必须为列表",
        )

    result: Dict[str, str] = {}
    for idx, item in enumerate(role_values):
        if not isinstance(item, dict):
            raise ParamValidationError(
                message=ResponseMessage.PARAM_FAIL,
                param_name=f"field_mapping.role_values[{idx}]",
                detail="role_values 列表元素必须为对象",
            )
        before = item.get("before")
        after = item.get("after")
        if before is None or after is None:
            raise ParamValidationError(
                message=ResponseMessage.PARAM_FAIL,
                param_name=f"field_mapping.role_values[{idx}]",
                detail="role_values 列表元素必须包含 before 和 after 字段",
            )
        result[str(before)] = str(after)
    return result


def _parse_custom(records: List[Dict[str, Any]], field_mapping: Dict[str, Any]) -> List[Dict[str, str]]:
    """按自定义字段映射解析。"""
    if not isinstance(field_mapping, dict):
        raise ParamValidationError(
            message=ResponseMessage.PARAM_FAIL,
            param_name="field_mapping",
            detail="field_mapping 必须为对象",
        )

    role_field = str(field_mapping.get("role_field") or "").strip()
    content_field = str(field_mapping.get("content_field") or "").strip()
    role_values_raw = field_mapping.get("role_values")

    if not role_field or not content_field:
        raise ParamValidationError(
            message=ResponseMessage.PARAM_FAIL,
            param_name="field_mapping",
            detail="field_mapping 必须包含 role_field 和 content_field",
        )

    role_values = _normalize_role_values(role_values_raw)

    messages: List[Dict[str, str]] = []
    for idx, item in enumerate(records):
        if not isinstance(item, dict):
            raise ParamValidationError(
                message=ResponseMessage.PARAM_FAIL,
                param_name=f"raw_messages[{idx}]",
                detail="元素必须为对象",
            )
        raw_role = item.get(role_field)
        raw_content = item.get(content_field)
        if raw_role is None:
            raise ParamValidationError(
                message=ResponseMessage.PARAM_FAIL,
                param_name=f"raw_messages[{idx}].{role_field}",
                detail=f"缺少字段 {role_field}",
            )
        mapped_role = role_values.get(str(raw_role))
        if mapped_role not in _VALID_ROLES:
            raise ParamValidationError(
                message=ResponseMessage.PARAM_FAIL,
                param_name=f"raw_messages[{idx}].{role_field}",
                detail=f"角色值 '{raw_role}' 映射结果非法，必须为 user/assistant/system 之一",
            )
        messages.append(
            {
                "role": str(mapped_role),
                "content": str(raw_content) if raw_content is not None else "",
            }
        )
    return messages


def _filter_empty(messages: List[Dict[str, str]]) -> List[Dict[str, str]]:
    """过滤 content 为 None 或空字符串的消息。"""
    return [m for m in messages if m.get("content") not in (None, "")]


def _compute_turns(messages: List[Dict[str, str]]) -> int:
    """计算 user+assistant 成对的轮次数（system 不计入）。"""
    count = 0
    i = 0
    while i < len(messages):
        if messages[i].get("role") == "user":
            if i + 1 < len(messages) and messages[i + 1].get("role") == "assistant":
                count += 1
                i += 2
                continue
        i += 1
    return count


def _truncate_turns(messages: List[Dict[str, str]], max_turns: int) -> List[Dict[str, str]]:
    """按 max_turns 从最近轮次向前保留。"""
    if max_turns < 1:
        max_turns = 1

    turns = _compute_turns(messages)
    if turns <= max_turns:
        return messages

    i = len(messages) - 1
    kept_turns = 0

    while i >= 0:
        if messages[i].get("role") == "assistant":
            if i - 1 >= 0 and messages[i - 1].get("role") == "user":
                kept_turns += 1
                if kept_turns == max_turns:
                    keep_start = i - 1
                    # user 前连续出现的 system 消息属于同一段上下文，需要一起保留。
                    while keep_start - 1 >= 0 and messages[keep_start - 1].get("role") == "system":
                        keep_start -= 1
                    return messages[keep_start:]
                i -= 2
                continue
        i -= 1

    return messages


def convert_messages(
    raw_messages: str,
    source_format: str,
    field_mapping: Dict[str, Any] | None,
    max_turns: int,
    system_prompt: str,
    query: str,
    rewritten_query: str,
) -> Dict[str, Any]:
    """主转换逻辑。"""
    if source_format not in _SUPPORTED_FORMATS:
        raise ParamValidationError(
            message=ResponseMessage.PARAM_FAIL,
            param_name="source_format",
            detail=f"source_format 非法，支持: {sorted(_SUPPORTED_FORMATS)}",
        )

    if source_format == "custom" and not field_mapping:
        raise ParamValidationError(
            message=ResponseMessage.PARAM_FAIL,
            param_name="field_mapping",
            detail="source_format=custom 时必须提供 field_mapping",
        )

    records = _parse_raw_messages(raw_messages)

    if source_format == "openai":
        messages = _parse_openai(records)
    elif source_format == "platform":
        messages = _parse_platform(records)
    else:
        messages = _parse_custom(records, field_mapping or {})

    messages = _filter_empty(messages)
    original_turns = _compute_turns(messages)
    messages = _truncate_turns(messages, max_turns)
    total_turns = _compute_turns(messages)

    # 注入 system prompt
    if system_prompt.strip():
        messages.insert(0, {"role": "system", "content": system_prompt.strip()})

    # 追加当前问题
    question = rewritten_query.strip() if rewritten_query.strip() else query.strip()
    if question:
        messages.append({"role": "user", "content": question})

    return {
        "messages": messages,
        "total_turns": total_turns,
        "original_turns": original_turns,
    }
