# -*- coding: utf-8 -*-

import json
from typing import Dict, Any
from .log import logger
from .response import ResponseCode, ResponseMessage
from .core import classify_intent


def run(inputs: Dict[str, Any]):
    """
    算子入口函数，输入输出需与 operator.yml 保持一致。
    """
    try:
        # 从输入中提取参数（与 operator.yml 中 param_id 对应）
        messages = inputs.get("messages", [])
        rewritten_query = inputs.get("rewritten_query", "")

        # 处理 expanded_queries 格式转换
        expanded_queries_input = inputs.get("expanded_queries", [])
        if expanded_queries_input and isinstance(expanded_queries_input[0], dict):
            # 如果是 TYPE_FORM_LIST 格式 [{"query": "..."}, ...]
            expanded_queries = [item.get("query", "") for item in expanded_queries_input]
        else:
            # 如果是简单列表格式 ["...", "..."]
            expanded_queries = expanded_queries_input

        llm_service = inputs.get("llm_service", {})

        intents = inputs.get("intents", [])

        # 参数校验
        if not messages or not llm_service:
            return {
                "code": ResponseCode.PARAM_FAIL,
                "msg": ResponseMessage.PARAM_FAIL,
                "data": {}
            }

        # 调用意图识别核心函数
        result = classify_intent(
            llm_service=llm_service,
            messages=messages,
            rewritten_query=rewritten_query,
            expanded_queries=expanded_queries,
            intents=intents
        )

        # 确保输出格式符合规范
        if not result:
            result = {"intent_label": "open_domain", "confidence": 0.0}

        return {
            "code": ResponseCode.SUCCESS,
            "msg": ResponseMessage.SUCCESS,
            "data": result
        }

    except Exception:
        logger.exception("intent_classifier run() 内发生业务异常")

        return {
            "code": ResponseCode.BUSINESS_FAIL,
            "msg": ResponseMessage.BUSINESS_FAIL,
            "data": {}
        }


if __name__ == "__main__":

    demo_input_simple_intents = {
        "messages": [
            {"role": "user", "content": "我银行卡密码忘了怎么办？"},
            {"role": "assistant", "content": "请问您银行卡属于哪个银行？"},
            {"role": "user", "content": "建设银行"}
        ],
        "rewritten_query": "银行卡密码忘了怎么办？",
        "expanded_queries": [
            {"query": "信用卡为什么会被冻结？如何解冻？"},
            {"query": "信用卡被暂停使用怎么办？"}
        ],
        "llm_service": {
            "base_url": "https://api.siliconflow.cn/v1",
            "api_key": "sk-piejpyvjrgkgqvfyggniqrfvdgicejhubzqxqhfezopbdyxm",
            "model_name": "Qwen/Qwen3-14B"
        },
        "intents": ["open_domain", "knowledge_base", "index_base"]
    }

    print(json.dumps(run(demo_input_simple_intents), ensure_ascii=False, indent=2))