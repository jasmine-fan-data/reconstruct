# -*- coding: utf-8 -*-

import json
from typing import Dict, Any
from log import logger
from response import ResponseCode, ResponseMessage
from core import classify_intent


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
    # 测试用例1：指标查询测试
    demo_input_index_test = {
        "messages": [
            {"role": "user", "content": "查询2023年通用设备制造业小型企业的流动资产周转率客群均值"}
        ],
        "rewritten_query": "",
        "expanded_queries": [],
        "llm_service": {
            "base_url": "https://api.siliconflow.cn/v1/chat/completions",
            "api_key": "sk-piejpyvjrgkgqvfyggniqrfvdgicejhubzqxqhfezopbdyxm",
            "model_name": "Qwen/Qwen3-14B"
        },
        "intents": ["open_domain", "knowledge_base", "index_base"]
    }

    # 测试用例2：知识库查询测试
    demo_input_knowledge_test = {
        "messages": [
            {"role": "user", "content": "我银行卡密码忘了怎么办？"}
        ],
        "rewritten_query": "银行卡密码忘了怎么办？",
        "expanded_queries": [
            {"query": "如何重置银行卡密码"},
            {"query": "想不起来银行卡密码了"}
        ],
        "llm_service": {
            "base_url": "https://api.siliconflow.cn/v1/chat/completions",
            "api_key": "sk-piejpyvjrgkgqvfyggniqrfvdgicejhubzqxqhfezopbdyxm",
            "model_name": "Qwen/Qwen3-14B"
        },
        "intents": ["open_domain", "knowledge_base", "index_base"]
    }

    # 测试用例3：开放问答测试
    demo_input_open_domain_test = {
        "messages": [
            {"role": "user", "content": "今天的天气怎么样？"}
        ],
        "rewritten_query": "",
        "expanded_queries": [],
        "llm_service": {
            "base_url": "https://api.siliconflow.cn/v1/chat/completions",
            "api_key": "sk-piejpyvjrgkgqvfyggniqrfvdgicejhubzqxqhfezopbdyxm",
            "model_name": "Qwen/Qwen3-14B"
        },
        "intents": ["open_domain", "knowledge_base", "index_base"]
    }

    print("=" * 50)
    print("测试用例1：指标查询")
    print("输入:", json.dumps(demo_input_index_test["messages"], ensure_ascii=False))
    result1 = run(demo_input_index_test)
    print("输出:", json.dumps(result1, ensure_ascii=False, indent=2))

    print("\n" + "=" * 50)
    print("测试用例2：知识库查询")
    print("输入:", json.dumps(demo_input_knowledge_test["messages"], ensure_ascii=False))
    result2 = run(demo_input_knowledge_test)
    print("输出:", json.dumps(result2, ensure_ascii=False, indent=2))

    print("\n" + "=" * 50)
    print("测试用例3：开放问答")
    print("输入:", json.dumps(demo_input_open_domain_test["messages"], ensure_ascii=False))
    result3 = run(demo_input_open_domain_test)
    print("输出:", json.dumps(result3, ensure_ascii=False, indent=2))