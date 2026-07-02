# -*- coding: utf-8 -*-
import json
from typing import Dict, Any
from log import logger
from response import ResponseCode, ResponseMessage
from core import classify_intent
#from intent_classifier.core import classify_intent   


def run(inputs: Dict[str, Any]):
    try:
        messages = inputs.get("messages")
        rewritten_query = inputs.get("rewritten_query", "")
        expanded_queries = inputs.get("expanded_queries") or []
        llm_service = inputs.get("llm_service")
        intents = inputs.get("intents", [])
        custom_intents = inputs.get("custom_intents", [])

        # 参数校验
        if not messages or not llm_service:
            return {
                "code": ResponseCode.PARAM_FAIL,
                "msg": ResponseMessage.PARAM_FAIL,
                "data": {}
            }

        log_prefix = "【intent_classifier】"
        result = classify_intent(
            llm_service=llm_service,
            messages=messages,
            rewritten_query=rewritten_query,
            expanded_queries=expanded_queries,
            intents=intents,
            custom_intents=custom_intents,
            log_prefix = log_prefix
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
            {"role": "user", "content": "20250131浦发境内的发行单位大额存单是多少"}
        ],
        "rewritten_query": "20250131浦发境内的发行单位大额存单是多少",
        "expanded_queries": [
          ],
        "llm_service": {
            "base_url": "http://msmpllm.spdb.com:8080/09t2ly/v1/chat/completions",
            "api_key": "o4ncynog7j74gl91az6gu5w0jwv5vqca",
            "model_name": "qwen"
        },
         "intents": ["open_domain", "knowledge_base","index_base"]
    }

    # 测试用例4：自定义意图测试 - 产品咨询
    demo_input_custom_intent_test = {
        "messages": [
            {"role": "user", "content": "信用卡年费是多少？"}
        ],
        "rewritten_query": "",
        "expanded_queries": [],
        "llm_service": {
            "base_url": "http://msmpllm.spdb.com:8080/09t2ly/v1/chat/completions",
            "api_key": "o4ncynog7j74gl91az6gu5w0jwv5vqca",
            "model_name": "qwen"
        },
        "intents": ["open_domain", "knowledge_base", "index_base"],
        "custom_intents": [
            {
                "label": "product_inquiry",
                "name": "产品咨询",
                "description": "用户询问银行产品的详细信息、办理条件、收费标准等",
                "few_shots": [
                    {"query": "信用卡年费是多少？"},
                    {"query": "理财产品的收益率怎么样？"}
                ]
            },
            {
                "label": "complaint",
                "name": "投诉建议",
                "description": "用户对服务不满意或提出改进建议",
                "few_shots": [
                    {"query": "你们的客服态度太差了"},
                    {"query": "建议增加夜间服务窗口"}
                ]
            }
        ]
    }

    # 测试用例5：自定义意图测试 - 投诉建议
    demo_input_complaint_test = {
        "messages": [
            {"role": "user", "content": "你们的服务太慢了，建议改进一下"}
        ],
        "rewritten_query": "",
        "expanded_queries": [],
        "llm_service": {
            "base_url": "http://msmpllm.spdb.com:8080/09t2ly/v1/chat/completions",
            "api_key": "o4ncynog7j74gl91az6gu5w0jwv5vqca",
            "model_name": "qwen"
        },
        "intents": ["open_domain", "knowledge_base", "index_base"],
        "custom_intents": [
            {
                "label": "product_inquiry",
                "name": "产品咨询",
                "description": "用户询问银行产品的详细信息、办理条件、收费标准等",
                "few_shots": [
                    {"query": "信用卡年费是多少？"},
                    {"query": "理财产品的收益率怎么样？"}
                ]
            },
            {
                "label": "complaint",
                "name": "投诉建议",
                "description": "用户对服务不满意或提出改进建议",
                "few_shots": [
                    {"query": "你们的客服态度太差了"},
                    {"query": "建议增加夜间服务窗口"}
                ]
            }
        ]
    }
    print(json.dumps(run(demo_input_custom_intent_test), ensure_ascii=False, indent=2))
#2024年12月全行的经济增加值是多少？