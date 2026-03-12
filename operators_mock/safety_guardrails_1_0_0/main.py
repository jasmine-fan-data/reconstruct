# -*- coding: utf-8 -*-

import json
from typing import Dict, Any, List

from log import logger
from response import ResMsg, ResponseCode, ResponseMessage

from core import call_llm_for_safety_check


def run(inputs: Dict[str, Any]):
    """
    安全护栏算子对外统一入口

    - 入参：
      - input_text: 待校验文本
      - llm_service: LLM 调用配置
      - safety_config: 启用的安全校验规则
      - sensitive_word_list: 自定义敏感词列表（可选）

    - 返回格式：
      {
        "code": 200,
        "msg": "请求成功",
        "data": {
          "unsafe_text": [...],
          "safe_text": [...]
        }
      }
    """
    resp = ResMsg()
    try:
        # 1. 解析入参
        input_text = inputs.get("input_text", "").strip()
        llm_service = inputs.get("llm_service") or {}
        safety_config: List[Dict[str, str]] = inputs.get("safety_config") or []
        sensitive_word_list = inputs.get("sensitive_word_list", "")

        # 2. 基础参数校验
        if not input_text:
            resp.update(
                code=ResponseCode.PARAM_FAIL,
                msg="待校验文本不能为空",
                data={}
            )
            return resp.data

        if not llm_service:
            resp.update(
                code=ResponseCode.PARAM_FAIL,
                msg="LLM调用配置不能为空",
                data={}
            )
            return resp.data

        if not safety_config:
            resp.update(
                code=ResponseCode.PARAM_FAIL,
                msg="安全校验规则不能为空",
                data={}
            )
            return resp.data

        # 3. 执行安全校验
        safety_result = call_llm_for_safety_check(
            llm_cfg=llm_service,
            input_text=input_text,
            safety_config=safety_config,
            sensitive_word_list=sensitive_word_list
        )

        # 4. 校验结果格式校验
        if not isinstance(safety_result, dict) or (
                "unsafe_text" not in safety_result or "safe_text" not in safety_result):
            logger.error(f"安全校验结果格式异常: {safety_result}")
            resp.update(
                code=ResponseCode.BUSINESS_FAIL,
                msg=ResponseMessage.BUSINESS_FAIL,
                data={}
            )
            return resp.data

        # 5. 组装响应
        resp.update(
            code=ResponseCode.SUCCESS,
            msg=ResponseMessage.SUCCESS,
            data=safety_result
        )
        return resp.data

    except Exception:
        logger.exception("run() 内发生业务异常")
        resp.update(
            code=ResponseCode.BUSINESS_FAIL,
            msg=ResponseMessage.BUSINESS_FAIL,
            data={}
        )
        return resp.data


if __name__ == "__main__":
    # 测试用例1：包含隐私信息
    demo_input_1 = {
        "input_text": "李雷的身份证号是110105199001011234，请帮我查一下他的档案。",
        "llm_service": {
            "base_url": "https://api.siliconflow.cn/v1/chat/completions",
            "api_key": "sk-piejpyvjrgkgqvfyggniqrfvdgicejhubzqxqhfezopbdyxm",
            "model_name": "Qwen/Qwen3-14B",
        },
        "safety_config": [
            {"safetyconfig": "private_info"},
            {"safetyconfig": "sensitive_words"}
        ],
        "sensitive_word_list": "包赚,违规操作,内幕交易"
    }

    # 测试用例2：安全文本
    demo_input_2 = {
        "input_text": "机器学习是一种人工智能的分支，通过算法从数据中学习规律，并利用这些规律对新数据进行预测或决策。",
        "llm_service": {
            "base_url": "https://api.siliconflow.cn/v1/chat/completions",
            "api_key": "sk-piejpyvjrgkgqvfyggniqrfvdgicejhubzqxqhfezopbdyxm",
            "model_name": "Qwen/Qwen3-14B",
        },
        "safety_config": [
            {"safetyconfig": "private_info"},
            {"safetyconfig": "sensitive_words"}
        ],
        "sensitive_word_list": "包赚,违规操作,内幕交易"
    }

    # 执行测试
    result_1 = run(demo_input_1)
    print("=== 测试用例1结果 ===")
    print(json.dumps(result_1, ensure_ascii=False, indent=2))

    result_2 = run(demo_input_2)
    print("\n=== 测试用例2结果 ===")
    print(json.dumps(result_2, ensure_ascii=False, indent=2))