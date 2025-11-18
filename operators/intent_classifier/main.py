# -*- coding: utf-8 -*-
import json
from typing import Dict, Any
from log import logger
from response import ResponseCode, ResponseMessage
from operators.intent_classifier.core import classify_intent

def run(inputs: Dict[str, Any]):
    try:
        messages = inputs.get("messages")
        rewritten_query = inputs.get("rewritten_query", "")
        expanded_queries = inputs.get("expanded_queries") or []
        llm_service = inputs.get("llm_service")
        schema = inputs.get("schema")

        # 参数校验
        if not messages or not llm_service:
            return {
                "code": ResponseCode.PARAM_FAIL,
                "msg": ResponseMessage.PARAM_FAIL,
                "data": {}
            }

        result = classify_intent(
            llm_service=llm_service,
            messages=messages,
            rewritten_query=rewritten_query,
            expanded_queries=expanded_queries,
            schema=schema
        )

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
    demo_input = {
        "messages": [
            {"role": "user", "content": "我银行卡密码忘了怎么办？"},
            {"role": "assistant", "content": "请问您银行卡属于哪个银行？"},
            {"role": "user", "content": "建设银行"}
        ],
        "rewritten_query": "银行卡密码忘了怎么办？",
        "expanded_queries": [
            "如何重置银行卡密码？",
            "想不起来银行卡密码了",
            "银行卡密码怎么重新设置"
        ],
        "llm_service": {
            "base_url": "https://api.siliconflow.cn/v1",
            "api_key": "sk-piejpyvjrgkgqvfyggniqrfvdgicejhubzqxqhfezopbdyxm",
            "model_name": "Qwen/Qwen3-14B"
        },
        "schema": { "intents": ["open_domain", "knowledge_base"]}
    }
    print(json.dumps(run(demo_input), ensure_ascii=False, indent=2))
