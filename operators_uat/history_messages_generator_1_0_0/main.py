# -*- coding: utf-8 -*-
"""history_messages_generator 算子入口

将原始历史对话记录转换为 OpenAI 标准 messages 格式。
"""

from __future__ import annotations

import json
from typing import Any, Dict

from log import logger
from response import (
    HistoryMessagesError,
    ParamValidationError,
    ResponseCode,
    ResponseMessage,
    ResMsg,
)
from core import convert_messages


def _try_parse_json(value: Any, param_name: str) -> Any:
    """若值为非空字符串则尝试 JSON 解析。"""
    if isinstance(value, str) and value.strip():
        try:
            return json.loads(value)
        except json.JSONDecodeError as exc:
            raise ParamValidationError(
                message=ResponseMessage.PARAM_FAIL,
                param_name=param_name,
                detail=f"{param_name} JSON 解析失败: {exc}",
            ) from exc
    return value


def _parse_field_mapping(field_mapping_raw: Any) -> Dict[str, Any]:
    """解析并规范化 field_mapping，支持字符串和对象。"""
    field_mapping = _try_parse_json(field_mapping_raw, "field_mapping")
    if not isinstance(field_mapping, dict):
        return field_mapping if field_mapping else {}

    if "role_values" in field_mapping:
        field_mapping["role_values"] = _try_parse_json(field_mapping["role_values"], "field_mapping.role_values")
    return field_mapping


def _validate(inputs: Dict[str, Any]) -> None:
    """前置校验：确保 inputs 为字典。"""
    if not isinstance(inputs, dict):
        raise ParamValidationError(
            message=ResponseMessage.PARAM_FAIL,
            param_name="inputs",
            detail="inputs 必须为对象",
        )


def run(inputs: Dict[str, Any]) -> Dict[str, Any]:
    """算子执行入口。

    Args:
        inputs: 输入参数字典。

    Returns:
        标准响应结构 ``{code, msg, data}``，不会向外部抛出异常。
    """
    resp = ResMsg()
    try:
        _validate(inputs)

        raw_messages = str(inputs.get("raw_messages") or "")
        source_format = str(inputs.get("source_format") or "").strip()
        query = str(inputs.get("query") or "")
        rewritten_query = str(inputs.get("rewritten_query") or "")
        system_prompt = str(inputs.get("system_prompt") or "")
        max_turns = inputs.get("max_turns", 10)
        field_mapping_raw = inputs.get("field_mapping") or {}

        field_mapping = _parse_field_mapping(field_mapping_raw)

        if not isinstance(max_turns, int):
            try:
                max_turns = int(max_turns)
            except (ValueError, TypeError) as exc:
                raise ParamValidationError(
                    message=ResponseMessage.PARAM_FAIL,
                    param_name="max_turns",
                    detail=f"max_turns 必须为整数: {exc}",
                ) from exc

        if not 1 <= max_turns <= 100:
            raise ParamValidationError(
                message=ResponseMessage.PARAM_FAIL,
                param_name="max_turns",
                detail="max_turns 必须在 1 到 100 之间",
            )

        logger.info(
            f"history_messages_generator start, source_format={source_format}, "
            f"max_turns={max_turns}, raw_messages_len={len(raw_messages)}"
        )

        data = convert_messages(
            raw_messages=raw_messages,
            source_format=source_format,
            field_mapping=field_mapping,
            max_turns=max_turns,
            system_prompt=system_prompt,
            query=query,
            rewritten_query=rewritten_query,
        )

        resp.update(code=ResponseCode.SUCCESS, msg=ResponseMessage.SUCCESS, data=data)
        return resp.data

    except ParamValidationError as exc:
        logger.warning(f"参数校验失败: {exc}")
        resp.update(code=ResponseCode.PARAM_FAIL, msg=f"{ResponseMessage.PARAM_FAIL}: {exc}", data={})
        return resp.data

    except HistoryMessagesError as exc:
        logger.error(f"业务处理失败: {exc}")
        resp.update(code=exc.code, msg=f"{ResponseMessage.BUSINESS_FAIL}: {exc}", data={})
        return resp.data

    except Exception as exc:
        logger.exception("run() 内发生未知异常")
        resp.update(code=ResponseCode.BUSINESS_FAIL, msg=f"{ResponseMessage.BUSINESS_FAIL}: {exc}", data={})
        return resp.data


if __name__ == "__main__":
    demo_inputs = {
        "raw_messages": json.dumps(
            [
                {"query": "你好", "answer": "你好，有什么可以帮您？"},
                {"query": "信用卡被冻结了", "answer": '{"llm_answer": "信用卡被冻结通常是由于风险监控触发..."}'},
            ],
            ensure_ascii=False,
        ),
        "source_format": "platform",
        "query": "那怎么解除冻结呢？",
        "rewritten_query": "信用卡被冻结后如何解除？",
        "system_prompt": "你是一个专业的银行客服助手，请用简洁专业的语言回答用户问题。",
        "max_turns": 5,
    }
    print(json.dumps(run(demo_inputs), ensure_ascii=False, indent=2))
