# -*- coding: utf-8 -*-

import json
from typing import Any, Dict, Tuple

from log import logger
from response import ResMsg, ResponseCode, ResponseMessage
from core import generate_clarification


def _validate_inputs(inputs: Dict[str, Any]) -> Tuple[bool, str]:
    """校验输入参数。

    Args:
        inputs: 输入数据字典。

    Returns:
        (是否通过, 错误消息)。
    """
    question = inputs.get("question")
    if not question or not str(question).strip():
        return False, "question is required"

    llm_service = inputs.get("llm_service")
    if not isinstance(llm_service, dict):
        return False, "llm_service is required"
    for field in ("base_url", "api_key", "model_name"):
        if not llm_service.get(field):
            return False, f"llm_service.{field} is required"

    return True, ""


def run(inputs: Dict[str, Any]) -> Dict[str, Any]:
    """查询澄清算子入口函数。

    Args:
        inputs: 输入数据字典，包含以下参数：
            - question (str): 用户当前问题
            - messages (list): 对话历史（可选）
            - llm_service (dict): LLM 服务配置
            - clarification_rules (list): 自定义规则（可选）
            - enable_fallback_generation (bool): 兜底开关（可选，默认 True）

    Returns:
        dict: 标准响应格式，包含 code、msg、data。
            data 字段包含：need_clarify、question、missing_types。
    """
    resp = ResMsg()
    try:
        # === 1. Parameter validation ===
        valid, err_msg = _validate_inputs(inputs)
        if not valid:
            resp.update(
                code=ResponseCode.PARAM_FAIL,
                msg=f"{ResponseMessage.PARAM_FAIL}: {err_msg}",
                data={},
            )
            return resp.data

        # === 2. Extract parameters ===
        question = str(inputs.get("question", "")).strip()
        messages = inputs.get("messages") or []
        llm_service = inputs.get("llm_service", {})
        custom_rules = inputs.get("clarification_rules") or []
        enable_fallback = inputs.get("enable_fallback_generation", True)
        if isinstance(enable_fallback, str):
            enable_fallback = enable_fallback.strip().lower() not in ("false", "0", "no", "")
        else:
            enable_fallback = bool(enable_fallback)

        # === 3. Business logic ===
        result = generate_clarification(
            question=question,
            messages=messages,
            llm_service=llm_service,
            custom_rules=custom_rules,
            enable_fallback=enable_fallback,
        )

        # === 4. Success response ===
        resp.update(code=ResponseCode.SUCCESS, msg=ResponseMessage.SUCCESS, data=result)
        return resp.data

    except Exception as e:
        logger.exception("clarification_generator operator execution error")
        resp.update(
            code=ResponseCode.BUSINESS_FAIL,
            msg=f"{ResponseMessage.BUSINESS_FAIL}: {str(e)}",
            data={
                "need_clarify": False,
                "question": "",
                "missing_types": [],
            },
        )
        return resp.data


if __name__ == "__main__":
    # 用例1：问题模糊，需要澄清
    demo_input_clarify = {
        "question": "那个指标是多少？",
        "messages": [],
        "llm_service": {
            "base_url": "https://api.siliconflow.cn/v1/chat/completions",
            "api_key": "sk-piejpyvjrgkgqvfyggniqrfvdgicejhubzqxqhfezopbdyxm",
            "model_name": "Qwen/Qwen3-14B",
        }
    }
    result1 = run(demo_input_clarify)
    print("【需要澄清】")
    print(json.dumps(result1, ensure_ascii=False, indent=2))
    print()

    # 用例2：问题清晰，无需澄清
    demo_input_clear = {
        "question": "2024年浦发银行的全年利润是多少？",
        "messages": [],
        "llm_service": {
            "base_url": "https://api.siliconflow.cn/v1/chat/completions",
            "api_key": "sk-piejpyvjrgkgqvfyggniqrfvdgicejhubzqxqhfezopbdyxm",
            "model_name": "Qwen/Qwen3-14B",
        }
    }
    result2 = run(demo_input_clear)
    print("【无需澄清】")
    print(json.dumps(result2, ensure_ascii=False, indent=2))
    print()

    # 用例3：问题本身模糊，但结合对话上下文可以明确，无需澄清
    demo_input_context = {
        "question": "那利润呢？",
        "messages": [
            {"role": "user", "content": "2024年浦发银行的营收是多少？"},
            {"role": "assistant", "content": "2024年浦发银行营收为1200亿元。"},
            {"role": "user", "content": "那利润呢？"},
        ],
        "llm_service": {
            "base_url": "https://api.siliconflow.cn/v1/chat/completions",
            "api_key": "sk-piejpyvjrgkgqvfyggniqrfvdgicejhubzqxqhfezopbdyxm",
            "model_name": "Qwen/Qwen3-14B",
        },
    }
    result3 = run(demo_input_context)
    print("【借助上下文无需澄清】")
    print(json.dumps(result3, ensure_ascii=False, indent=2))
