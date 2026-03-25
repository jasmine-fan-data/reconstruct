# -*- coding: utf-8 -*-

import json
from typing import Dict, Any, List, Tuple, Optional

from log import logger
from response import ResMsg, ResponseCode, ResponseMessage

# 假设 core.py 中提供了处理文本风格转换的核心 LLM 调用逻辑
from core import call_llm_for_style_transfer

# 允许的消息角色
_ALLOWED_MESSAGE_ROLES = {"system", "user", "assistant"}

# 允许的风格配置
_ALLOWED_STYLE_CONFIGS = {"formal", "casual", "academic", "simple", "other"}


def _validate(inputs: dict) -> Tuple[Optional[dict], Optional[str]]:
    """统一校验入口参数，并返回归一化后的结果。

    Args:
        inputs: 算子输入参数

    Returns:
        (validated_data, error): 校验通过返回归一化后的数据和None，否则返回None和错误信息
    """

    # 1. 校验 messages 参数（必填）
    messages_raw = inputs.get("messages")
    if not isinstance(messages_raw, list) or not messages_raw:
        return None, "messages 必须为非空数组"

    messages: List[Dict[str, str]] = []
    for index, msg in enumerate(messages_raw):
        if not isinstance(msg, dict):
            return None, f"messages[{index}] 必须为对象"

        role = msg.get("role")
        content = msg.get("content")

        if role is None or content is None:
            return None, f"messages[{index}] 需包含 role 与 content 字段"

        if not isinstance(role, str) or role not in _ALLOWED_MESSAGE_ROLES:
            return None, f"messages[{index}].role 必须为 system/user/assistant 之一"

        if not isinstance(content, str) or not content.strip():
            return None, f"messages[{index}].content 必须为非空字符串"

        messages.append({"role": role, "content": content.strip()})

    # 2. 校验 llm_service 参数（必填）
    llm_service_raw = inputs.get("llm_service")
    if not isinstance(llm_service_raw, dict):
        return None, "llm_service 必须为对象"

    base_url = llm_service_raw.get("base_url")
    api_key = llm_service_raw.get("api_key")
    model_name = llm_service_raw.get("model_name") or llm_service_raw.get("model")

    if not isinstance(base_url, str) or not base_url.strip():
        return None, "llm_service.base_url 必须为非空字符串"

    if not isinstance(api_key, str) or not api_key.strip():
        return None, "llm_service.api_key 必须为非空字符串"

    if not isinstance(model_name, str) or not model_name.strip():
        return None, "llm_service.model_name 必须为非空字符串"

    llm_service = dict(llm_service_raw)
    llm_service["base_url"] = base_url.strip()
    llm_service["api_key"] = api_key.strip()
    llm_service["model_name"] = model_name.strip()

    # 3. 校验 style_config 参数（必填）
    style_config_raw = inputs.get("style_config")
    if not isinstance(style_config_raw, str):
        return None, "style_config 必须为字符串"

    style_config = style_config_raw.strip()
    if not style_config:
        return None, "style_config 不能为空"

    if style_config not in _ALLOWED_STYLE_CONFIGS:
        return None, f"style_config 必须为以下值之一: {', '.join(sorted(_ALLOWED_STYLE_CONFIGS))}"

    # 4. 校验 extra_prompt 参数（可选）
    extra_prompt_raw = inputs.get("extra_prompt", "")
    if extra_prompt_raw is not None and not isinstance(extra_prompt_raw, str):
        return None, "extra_prompt 必须为字符串"

    extra_prompt = extra_prompt_raw.strip() if isinstance(extra_prompt_raw, str) else ""

    # 特殊校验：style_config为other时，extra_prompt必填
    if style_config == "other" and not extra_prompt:
        return None, "自定义风格时，提示词参数extra_prompt不能为空"

    return {
        "messages": messages,
        "llm_service": llm_service,
        "style_config": style_config,
        "extra_prompt": extra_prompt,
    }, None


def run(inputs: Dict[str, Any]):
    """
    文本风格转换算子对外统一入口（仅支持非流式）。

    - 入参：
      - messages: 待补全的对话消息列表（支持多轮对话上下文）
      - llm_service: LLM 调用配置
      - style_config: 目标风格选项
      - extra_prompt: 自定义提示词（style_config为other时必填）

    - 返回格式：
      {
        "code": 200,
        "msg": "请求成功",
        "data": {
          "transfered_text": "风格转换后的文本内容"
        }
      }
    """
    resp = ResMsg()
    default_data = {}

    try:
        # 参数校验
        validated, err = _validate(inputs)
        if err:
            resp.update(
                code=ResponseCode.PARAM_FAIL,
                msg=f"{ResponseMessage.PARAM_FAIL}: {err}",
                data=default_data
            )
            return resp.data

        messages = validated["messages"]
        llm_service = validated["llm_service"]
        style_config = validated["style_config"]
        extra_prompt = validated["extra_prompt"]

        # 调用核心风格转换逻辑
        r = call_llm_for_style_transfer(
            llm_cfg=llm_service,
            style_config=style_config,
            extra_prompt=extra_prompt,
            messages=messages
        )

        # 解析 core 返回的数据
        final_data = {}
        if isinstance(r, str):
            final_data = {"transfered_text": r.strip()}
        elif isinstance(r, dict) and "transfered_text" in r:
            final_data = r
        else:
            logger.error(f"LLM 返回了未知类型或缺失关键字段: {r}，无法解析")
            resp.update(
                code=ResponseCode.BUSINESS_FAIL,
                msg=ResponseMessage.BUSINESS_FAIL,
                data=default_data
            )
            return resp.data

        resp.update(
            code=ResponseCode.SUCCESS,
            msg=ResponseMessage.SUCCESS,
            data=final_data
        )
        return resp.data

    except Exception:
        logger.exception("run() 内发生业务异常")
        resp.update(
            code=ResponseCode.BUSINESS_FAIL,
            msg=ResponseMessage.BUSINESS_FAIL,
            data=default_data
        )
        return resp.data


if __name__ == "__main__":
    demo_input = {
        "messages":[
            {
              "role": "assistant",
              "content": "您的信用卡已逾期90天，已被系统冻结。请立即结清欠款，否则将影响个人征信记录。"
            }
        ],
        "llm_service": {
            "base_url": "https://api.siliconflow.cn/v1/chat/completions",
            "api_key": "sk-piejpyvjrgkgqvfyggniqrfvdgicejhubzqxqhfezopbdyxm",
            "model_name": "Qwen/Qwen3-14B",
        },
        "style_config": "other",
        "extra_prompt": "温柔、亲切、带有安抚情绪的客服语气，多用敬语和语气词"
    }

    result = run(demo_input)
    logger.info(json.dumps(result, ensure_ascii=False, indent=2))