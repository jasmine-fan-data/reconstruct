# operators_mock/context_compressor_1_0_0/main.py
# -*- coding: utf-8 -*-
"""context_compressor 算子入口。

对 OpenAI 标准 messages 数组进行上下文压缩。
"""

from __future__ import annotations

from typing import Any, Dict

from log import logger
from response import (
    ContextCompressorError,
    ParamValidationError,
    ResponseCode,
    ResponseMessage,
    ResMsg,
)
from core import (
    _messages_tokens,
    extract_key_strategy,
    summarize_strategy,
    truncate_strategy,
)


VALID_STRATEGIES = {"truncate", "summarize", "extract_key"}


def _default_error_data(inputs: Any) -> Dict[str, Any]:
    """构造异常响应的默认数据。"""
    return {
        "messages": [],
        "strategy": inputs.get("strategy", "") if isinstance(inputs, dict) else "",
        "original_tokens": 0,
        "compressed_tokens": 0,
    }


def _validate_inputs(inputs: Dict[str, Any]) -> Dict[str, Any]:
    """前置校验并返回归一化后的输入参数。"""
    if not isinstance(inputs, dict):
        raise ParamValidationError(
            message=ResponseMessage.PARAM_FAIL,
            param_name="inputs",
            detail="inputs 必须为对象",
        )

    messages = inputs.get("messages")
    if not isinstance(messages, list):
        raise ParamValidationError(
            message=ResponseMessage.PARAM_FAIL,
            param_name="messages",
            detail="messages 必须为数组",
        )

    normalized_messages = []
    for idx, msg in enumerate(messages):
        if not isinstance(msg, dict):
            raise ParamValidationError(
                message=ResponseMessage.PARAM_FAIL,
                param_name="messages",
                detail=f"messages[{idx}] 必须为对象",
            )
        if "role" not in msg:
            raise ParamValidationError(
                message=ResponseMessage.PARAM_FAIL,
                param_name="messages",
                detail=f"messages[{idx}] 缺少 role 字段",
            )
        if "content" not in msg:
            raise ParamValidationError(
                message=ResponseMessage.PARAM_FAIL,
                param_name="messages",
                detail=f"messages[{idx}] 缺少 content 字段",
            )
        normalized_messages.append(
            {
                "role": str(msg.get("role", "")),
                "content": str(msg.get("content", "")),
            }
        )

    strategy = inputs.get("strategy")
    if not strategy or not isinstance(strategy, str):
        raise ParamValidationError(
            message=ResponseMessage.PARAM_FAIL,
            param_name="strategy",
            detail="strategy 必填且必须为字符串",
        )
    if strategy not in VALID_STRATEGIES:
        raise ParamValidationError(
            message=ResponseMessage.PARAM_FAIL,
            param_name="strategy",
            detail=f"strategy 必须为 {' / '.join(VALID_STRATEGIES)} 之一",
        )

    max_tokens = inputs.get("max_tokens", 4000)
    if not isinstance(max_tokens, int):
        try:
            max_tokens = int(max_tokens)
        except (ValueError, TypeError) as exc:
            raise ParamValidationError(
                message=ResponseMessage.PARAM_FAIL,
                param_name="max_tokens",
                detail=f"max_tokens 必须为整数: {exc}",
            ) from exc
    if not 1 <= max_tokens <= 100000:
        raise ParamValidationError(
            message=ResponseMessage.PARAM_FAIL,
            param_name="max_tokens",
            detail="max_tokens 必须在 1 到 100000 之间",
        )

    if strategy in ("summarize", "extract_key"):
        llm_service = inputs.get("llm_service")
        if not llm_service or not isinstance(llm_service, dict):
            raise ParamValidationError(
                message=ResponseMessage.PARAM_FAIL,
                param_name="llm_service",
                detail=f"strategy={strategy} 时必须提供 llm_service",
            )
        for field in ("base_url", "api_key", "model_name"):
            if not llm_service.get(field):
                raise ParamValidationError(
                    message=ResponseMessage.PARAM_FAIL,
                    param_name="llm_service",
                    detail=f"llm_service 缺少必填字段 {field}",
                )

    reserve_turns = inputs.get("reserve_turns", 1)
    if not isinstance(reserve_turns, int):
        try:
            reserve_turns = int(reserve_turns)
        except (ValueError, TypeError) as exc:
            raise ParamValidationError(
                message=ResponseMessage.PARAM_FAIL,
                param_name="reserve_turns",
                detail=f"reserve_turns 必须为整数: {exc}",
            ) from exc
    if reserve_turns < 0:
        raise ParamValidationError(
            message=ResponseMessage.PARAM_FAIL,
            param_name="reserve_turns",
            detail="reserve_turns 不能为负数",
        )

    normalized_inputs = dict(inputs)
    normalized_inputs["messages"] = normalized_messages
    normalized_inputs["strategy"] = strategy
    normalized_inputs["max_tokens"] = max_tokens
    normalized_inputs["reserve_turns"] = reserve_turns
    return normalized_inputs


def run(inputs: Dict[str, Any]) -> Dict[str, Any]:
    """算子执行入口。

    Args:
        inputs: 输入参数字典。

    Returns:
        标准响应结构 ``{code, msg, data}``，不会向外部抛出异常。
    """
    resp = ResMsg()
    try:
        normalized_inputs = _validate_inputs(inputs)

        messages = normalized_inputs.get("messages", [])
        requested_strategy = normalized_inputs.get("strategy")
        max_tokens = normalized_inputs.get("max_tokens", 4000)
        reserve_turns = normalized_inputs.get("reserve_turns", 1)
        llm_service = normalized_inputs.get("llm_service", {})

        original_tokens = _messages_tokens(messages)

        logger.info(
            f"context_compressor start, strategy={requested_strategy}, "
            f"max_tokens={max_tokens}, original_tokens={original_tokens}, "
            f"messages_count={len(messages)}"
        )

        if requested_strategy == "truncate":
            compressed = truncate_strategy(messages, max_tokens)
            applied_strategy = "truncate"
        elif requested_strategy == "summarize":
            compressed, applied_strategy = summarize_strategy(messages, max_tokens, llm_service, reserve_turns)
        else:  # extract_key
            compressed, applied_strategy = extract_key_strategy(messages, max_tokens, llm_service, reserve_turns)

        compressed_tokens = _messages_tokens(compressed)

        data = {
            "messages": compressed,
            "strategy": applied_strategy,
            "original_tokens": original_tokens,
            "compressed_tokens": compressed_tokens,
        }

        resp.update(code=ResponseCode.SUCCESS, msg=ResponseMessage.SUCCESS, data=data)
        return resp.data

    except ParamValidationError as exc:
        logger.warning(f"参数校验失败: {exc}")
        resp.update(
            code=ResponseCode.PARAM_FAIL,
            msg=f"{ResponseMessage.PARAM_FAIL}: {exc}",
            data=_default_error_data(inputs),
        )
        return resp.data

    except ContextCompressorError as exc:
        logger.error(f"业务处理失败: {exc}")
        resp.update(
            code=exc.code,
            msg=f"{ResponseMessage.BUSINESS_FAIL}: {exc}",
            data=_default_error_data(inputs),
        )
        return resp.data

    except Exception as exc:
        logger.exception("run() 内发生未知异常")
        resp.update(
            code=ResponseCode.BUSINESS_FAIL,
            msg=f"{ResponseMessage.BUSINESS_FAIL}: {exc}",
            data=_default_error_data(inputs),
        )
        return resp.data


if __name__ == "__main__":
    import json

    # --- 用例1：规则截断策略 ---
    truncate_inputs = {
        "messages": [
            {"role": "system", "content": "你是一个客服助手。"},
            {"role": "user", "content": "你好"},
            {"role": "assistant", "content": "你好！有什么可以帮您？"},
            {"role": "user", "content": "信用卡额度怎么提升？"},
            {"role": "assistant", "content": "信用卡额度提升可以通过手机银行申请。"},
        ],
        "strategy": "truncate",
        "max_tokens": 15,
        "reserve_turns": 1
    }
    print("=== truncate ===")
    print(json.dumps(run(truncate_inputs), ensure_ascii=False, indent=2))

    # --- 用例2：语义摘要策略（调用大模型） ---
    summarize_inputs = {
        "messages": [
            {"role": "system", "content": "你是一个银行客服助手。"},
            {"role": "user", "content": "我想了解一下你们的信用卡产品"},
            {"role": "assistant", "content": "好的，我们有多种信用卡产品，包括标准白金卡、精英卡和商务卡。请问您对哪种比较感兴趣？"},
            {"role": "user", "content": "白金卡的年费是多少？有什么权益？"},
            {
                "role": "assistant",
                "content": "白金卡主卡年费为680元/年，主要权益包括：机场贵宾厅、高铁贵宾室、酒店优惠、积分加倍等。当年消费满12次可免次年年费。",
            },
            {"role": "user", "content": "那怎么申请白金卡呢？需要什么条件？"},
        ],
        "strategy": "summarize",
        "max_tokens": 4000,
        "llm_service": {
            "base_url": "http://msmpllm.spdb.com:8080/09t2ly/v1/chat/completions",
            "api_key": "o4ncynog7j74gl91az6gu5w0jwv5vqca",
            "model_name": "qwen"
        },
        "reserve_turns": 1,
    }
    print("\n=== summarize ===")
    print(json.dumps(run(summarize_inputs), ensure_ascii=False, indent=2))
