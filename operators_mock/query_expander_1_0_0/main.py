# -*- coding: utf-8 -*-

import json
from typing import Dict, Any, List, Tuple, Optional

from log import logger
from response import ResMsg, ResponseCode, ResponseMessage

# 引入核心扩展逻辑
from core import call_llm_for_expand

# 允许的消息角色
_ALLOWED_MESSAGE_ROLES = {"system", "user", "assistant"}

# 允许的扩展类型
_ALLOWED_EXPAND_TYPES = {"broaden", "deepen", "diverse_angles"}


def _validate(inputs: dict) -> Tuple[Optional[dict], Optional[str]]:
    """统一校验入口参数，并返回归一化后的结果。

    Args:
        inputs: 算子输入参数

    Returns:
        (validated_data, error): 校验通过返回归一化后的数据和None，否则返回None和错误信息
    """
    # 1. 校验 messages 参数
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

    # 2. 校验 llm_service 参数
    llm_service_raw = inputs.get("llm_service")
    if not isinstance(llm_service_raw, dict):
        return None, "llm_service 必须为对象"

    base_url = llm_service_raw.get("base_url")
    api_key = llm_service_raw.get("api_key")
    model_name = llm_service_raw.get("model_name")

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

    # 3. 校验 expand_type 参数（可选）
    expand_type_raw = inputs.get("expand_type", "broaden")
    if expand_type_raw is not None and not isinstance(expand_type_raw, str):
        return None, "expand_type 必须为字符串"

    expand_type = expand_type_raw.strip() if isinstance(expand_type_raw, str) else "broaden"
    if expand_type and expand_type not in _ALLOWED_EXPAND_TYPES:
        return None, "expand_type 必须为 broaden/deepen/diverse_angles 之一"

    # 4. 校验 expand_size 参数（可选）
    expand_size_raw = inputs.get("expand_size", 3)
    if expand_size_raw is not None:
        try:
            expand_size = int(expand_size_raw)
            if expand_size < 1 or expand_size > 10:
                return None, "expand_size 必须为 1-10 之间的整数"
        except (ValueError, TypeError):
            return None, "expand_size 必须为整数"
    else:
        expand_size = 3

    # 5. 校验 extra_context 参数（可选）
    extra_context_raw = inputs.get("extra_context", "")
    if extra_context_raw is not None and not isinstance(extra_context_raw, str):
        return None, "extra_context 必须为字符串"

    extra_context = extra_context_raw.strip() if isinstance(extra_context_raw, str) else ""

    return {
        "messages": messages,
        "llm_service": llm_service,
        "expand_type": expand_type,
        "expand_size": expand_size,
        "extra_context": extra_context,
    }, None


def run(inputs: Dict[str, Any]):
    """
    扩展问题生成算子对外统一入口

    - 入参：
      - messages: 对话消息列表（必填）
      - llm_service: 大模型配置（必填）
      - expand_type: 扩展方向（可选，默认broaden）
      - expand_size: 生成数量（可选，默认3）
      - extra_context: 额外上下文（可选）

    - 返回格式：
      {
        "code": 200,
        "msg": "请求成功",
        "data": {
          "expanded_queries": [...]
        }
      }
    """
    resp = ResMsg()
    default_data = {}

    try:
        # 统一参数校验
        validated_data, error = _validate(inputs)
        if error:
            resp.update(
                code=ResponseCode.PARAM_FAIL,
                msg=f"{ResponseMessage.PARAM_FAIL}: {error}",
                data=default_data
            )
            return resp.data

        # 提取校验后的参数
        messages = validated_data["messages"]
        llm_service = validated_data["llm_service"]
        expand_type = validated_data["expand_type"]
        expand_size = validated_data["expand_size"]
        extra_context = validated_data["extra_context"]

        # 调用核心扩展逻辑
        expand_result = call_llm_for_expand(
            llm_cfg=llm_service,
            messages=messages,
            expand_type=expand_type,
            expand_size=expand_size,
            extra_context=extra_context
        )

        # 解析核心返回结果
        final_data = {}
        if isinstance(expand_result, dict) and "expanded_queries" in expand_result:
            final_data = expand_result
        else:
            logger.error(f"核心逻辑返回了未知格式：{expand_result}，无法解析")
            resp.update(
                code=ResponseCode.BUSINESS_FAIL,
                msg=ResponseMessage.BUSINESS_FAIL,
                data=default_data
            )
            return resp.data

        # 组装成功响应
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
    # 测试用例：横向拓宽
    demo_input_broaden = {
        "messages":[
            {
              "role": "user",
              "content": "我想了解一下适合老年人的理财。"
            },
            {
              "role": "assistant",
              "content": "您好！我们有大额存单和R1级别的低风险理财产品，非常适合对安全性要求较高的客户。"
            },
            {
              "role": "user",
              "content": "你们银行的理财产品有风险吗？"
            }
        ],
        "llm_service": {
            "base_url": "https://api.siliconflow.cn/v1/chat/completions",
            "api_key": "sk-piejpyvjrgkgqvfyggniqrfvdgicejhubzqxqhfezopbdyxm",
            "model_name": "Qwen/Qwen3-14B",
        },
        "expand_type": "broaden",
        "expand_size": 3,
        "extra_context": "用户为60岁以上的退休老人，风险承受能力较低，正在咨询大额存单和R1级别理财产品。"
    }

    # 测试用例：深度追问
    demo_input_deepen = {
        "messages":[
            {
              "role": "user",
              "content": "我想了解一下适合老年人的理财。"
            },
            {
              "role": "assistant",
              "content": "您好！我们有大额存单和R1级别的低风险理财产品，非常适合对安全性要求较高的客户。"
            },
            {
              "role": "user",
              "content": "你们银行的理财产品有风险吗？"
            }
        ],
        "llm_service": {
            "base_url": "https://api.siliconflow.cn/v1/chat/completions",
            "api_key": "sk-piejpyvjrgkgqvfyggniqrfvdgicejhubzqxqhfezopbdyxm",
            "model_name": "Qwen/Qwen3-14B",
        },
        "expand_type": "deepen",
        "expand_size": 2,
        "extra_context": "用户为60岁以上的退休老人，风险承受能力较低，正在咨询大额存单和R1级别理财产品。"
    }

    # 执行测试
    result_broaden = run(demo_input_broaden)
    print("=== 横向拓宽扩展结果 ===")
    print(json.dumps(result_broaden, ensure_ascii=False, indent=2))

    result_deepen = run(demo_input_deepen)
    print("\n=== 深度追问扩展结果 ===")
    print(json.dumps(result_deepen, ensure_ascii=False, indent=2))