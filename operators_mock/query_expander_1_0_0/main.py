# -*- coding: utf-8 -*-

import json
from typing import Dict, Any, List

from log import logger
from response import ResMsg, ResponseCode, ResponseMessage

# 引入核心扩展逻辑
from core import call_llm_for_expand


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
    try:
        # 1. 解析入参
        messages: List[Dict[str, Any]] = inputs.get("messages", [])
        llm_service = inputs.get("llm_service") or {}
        expand_type = inputs.get("expand_type", "broaden").strip()
        expand_size = inputs.get("expand_size", 3)
        extra_context = inputs.get("extra_context", "").strip()

        # 2. 基础参数校验
        if not messages or not isinstance(messages, list):
            resp.update(
                code=ResponseCode.PARAM_FAIL,
                msg="参数校验失败：messages必须为非空列表",
                data={}
            )
            return resp.data

        if not llm_service or not all([llm_service.get("base_url"), llm_service.get("api_key"), llm_service.get("model_name")]):
            resp.update(
                code=ResponseCode.PARAM_FAIL,
                msg="参数校验失败：llm_service需包含base_url、api_key、model_name",
                data={}
            )
            return resp.data

        # 3. 扩展数量校验（确保≥1）
        try:
            expand_size = max(int(expand_size), 1)
        except (ValueError, TypeError):
            expand_size = 3
            logger.warning("expand_size参数无效，已重置为默认值3")

        # 4. 扩展方向校验（兜底为broaden）
        valid_expand_types = ["broaden", "deepen", "diverse_angles"]
        if expand_type not in valid_expand_types:
            expand_type = "broaden"
            logger.warning(f"expand_type参数无效（{expand_type}），已重置为默认值broaden")

        # 5. 调用核心扩展逻辑
        expand_result = call_llm_for_expand(
            llm_cfg=llm_service,
            messages=messages,
            expand_type=expand_type,
            expand_size=expand_size,
            extra_context=extra_context
        )

        # 6. 解析核心返回结果
        final_data = {}
        if isinstance(expand_result, dict) and "expanded_queries" in expand_result:
            final_data = expand_result
        else:
            logger.error(f"核心逻辑返回了未知格式：{expand_result}，无法解析")
            resp.update(
                code=ResponseCode.BUSINESS_FAIL,
                msg=ResponseMessage.BUSINESS_FAIL,
                data={}
            )
            return resp.data

        # 7. 组装成功响应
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
            data={}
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
    logger.info("=== 横向拓宽扩展结果 ===")
    logger.info(json.dumps(result_broaden, ensure_ascii=False, indent=2))

    result_deepen = run(demo_input_deepen)
    logger.info("\n=== 深度追问扩展结果 ===")
    logger.info(json.dumps(result_deepen, ensure_ascii=False, indent=2))