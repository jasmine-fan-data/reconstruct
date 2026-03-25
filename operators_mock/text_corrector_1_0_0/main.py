# -*- coding: utf-8 -*-

import json
from typing import Dict, Any, List, Tuple, Optional

from log import logger
from response import ResMsg, ResponseCode, ResponseMessage

# 假设 core.py 中提供了处理文本纠错的核心 LLM 调用逻辑
from core import call_llm_for_correction

# 允许的消息角色
_ALLOWED_MESSAGE_ROLES = {"system", "user", "assistant"}


def _validate(inputs: dict) -> Tuple[Optional[dict], Optional[str]]:
    """统一校验入口参数，并返回归一化后的结果。

    Args:
        inputs: 算子输入参数

    Returns:
        (validated_data, error): 校验通过返回归一化后的数据和None，否则返回None和错误信息
    """

    # 1. 校验 messages 参数（可选）
    messages_raw = inputs.get("messages")
    messages: List[Dict[str, str]] = []

    if messages_raw is not None:
        if not isinstance(messages_raw, list):
            return None, "messages 必须为数组"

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

    # 3. 校验 correct_prompt 参数（可选）
    correct_prompt_raw = inputs.get("correct_prompt", "")
    if correct_prompt_raw is not None and not isinstance(correct_prompt_raw, str):
        return None, "correct_prompt 必须为字符串"

    correct_prompt = correct_prompt_raw.strip() if isinstance(correct_prompt_raw, str) else ""

    return {
        "messages": messages,
        "llm_service": llm_service,
        "correct_prompt": correct_prompt,
    }, None


def run(inputs: Dict[str, Any]):
    """
    文本纠错算子对外统一入口（仅支持非流式输出）。

    - 入参：
      - correct_prompt: 纠错提示词
      - llm_service: LLM 调用配置
      - messages: 历史会话（可选）

    - 返回格式：
      {
        "code": 200,
        "msg": "请求成功",
        "data": {
          "corrected_text": "今天的天气真的很不错，我们去打篮球吧。"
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
        correct_prompt = validated["correct_prompt"]

        # 强制使用非流式调用获取完整结果
        r = call_llm_for_correction(
            llm_cfg=llm_service,
            correct_prompt=correct_prompt,
            messages=messages
        )

        # 正常非流式情况：解析 core 返回的数据
        # 兼容 core 返回纯字符串 或者 返回 {"corrected_text": "..."} 字典
        final_data = {}
        if isinstance(r, str):
            final_data = {"corrected_text": r.strip()}
        elif isinstance(r, dict) and "corrected_text" in r:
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
        "messages": [
            { "role": "user", "content": "帮我修改一下这句话里面的错别字。" },
            { "role": "assistant", "content": "好的，请发送您需要纠错的文本。" },
            { "role": "user", "content": "今天的天气真的很不错，我们去打蓝球把。" }
        ],
        "correct_prompt": "你是一个专业的文本纠错助手。请检查输入文本中的错别字、语法错误和标点问题，并直接输出纠错后的文本，不需要任何解释。",
        "llm_service": {
            "base_url": "https://api.siliconflow.cn/v1/chat/completions",
            "api_key": "sk-piejpyvjrgkgqvfyggniqrfvdgicejhubzqxqhfezopbdyxm",
            "model_name": "Qwen/Qwen3-14B",
        }
    }

    result = run(demo_input)
    logger.info(json.dumps(result, ensure_ascii=False, indent=2))