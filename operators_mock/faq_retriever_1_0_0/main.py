# -*- coding: utf-8 -*-

import json
from typing import Dict, Any, List
from log import logger
from response import ResponseCode, ResponseMessage
from core import match_faq, extract_answer_from_content


def run(inputs: Dict[str, Any]):
    """
    faq_retriever 算子入口，输入输出需与 operator.yml 保持一致。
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

        vector_store = inputs.get("vector_store", {})
        embedding_service = inputs.get("embedding_service", {})

        # 处理 index_config 格式转换
        index_config_input = inputs.get("index_config", [])
        index_config = []
        for item in index_config_input:
            if isinstance(item, dict):
                index_config.append(item)
            else:
                # 如果是其他格式，尝试转换
                index_config.append({
                    "index_name": str(item) if item else "",
                    "top_k": 5
                })

        confidence_threshold = inputs.get("confidence_threshold", 0.9)

        # 参数校验
        if not messages or not index_config or not embedding_service:
            logger.error("faq_retriever 参数校验失败：messages/index_config/embedding_service 不能为空")
            return {
                "code": ResponseCode.PARAM_FAIL,
                "msg": ResponseMessage.PARAM_FAIL,
                "data": {}
            }

        # 取最大的 top_k
        top_k = 5  # 默认值
        if index_config:
            top_k = max([cfg.get("top_k", 5) for cfg in index_config])

        # 使用 embedding_service + 本地 FAQ 数据做模拟匹配
        candidates = match_faq(
            rewritten_query=rewritten_query,
            expanded_queries=expanded_queries,
            messages=messages,
            embedding_service=embedding_service,
            top_k=top_k,
        )

        # 命中判断
        hit = False
        faq_id = ""
        faq_answer = ""

        if candidates:
            best = candidates[0]
            best_score = best.get("score", 0.0)
            logger.info(f"最佳候选得分: {best_score}, 阈值: {confidence_threshold}")

            if best_score >= confidence_threshold:
                hit = True
                # 从metadata中获取doc_id
                metadata = best.get("metadata", {})
                faq_id = metadata.get("doc_id", "")
                # 从content中提取答案
                faq_answer = extract_answer_from_content(best.get("content", ""))
                logger.info(f"命中FAQ: ID={faq_id}")

        return {
            "code": ResponseCode.SUCCESS,
            "msg": ResponseMessage.SUCCESS,
            "data": {
                "hit": hit,
                "faq_id": faq_id,
                "faq_answer": faq_answer,
                "candidates": candidates
            }
        }

    except Exception as e:
        logger.exception("faq_retriever run() 内发生业务异常")
        return {
            "code": ResponseCode.BUSINESS_FAIL,
            "msg": ResponseMessage.BUSINESS_FAIL,
            "data": {}
        }


if __name__ == "__main__":
    demo_input = {
        "intent_label": "knowledge_base",
        "messages": [
            {
                "role": "user",
                "content": "我银行卡密码忘了怎么办？"
            },
            {
                "role": "assistant",
                "content": "请问您银行卡属于哪个银行？"
            },
            {
                "role": "user",
                "content": "是建设银行的"
            }
        ],
        "rewritten_query": "银行卡密码忘了怎么办？",
        "expanded_queries": [
            {"query": "如何重置银行卡密码？"},
            {"query": "想不起来银行卡密码了"},
            {"query": "银行卡密码怎么重新设置"}
        ],
        "vector_store": {
            "TRS_DATABASE_HOSTS": "http://10.11.133.1:8088;http://10.11.133.2:8088",
            "TRS_DATABASE_DB": "index_qa_db",
            "TRS_DATABASE_LICENSE": "xxxx"
        },
        "embedding_service": {
            "ModelSDKUrl": "http://21.64.210.175/api/esf/gateway",
            "SourceSysId": "05600004",
            "ConsumerId": "10890001",
            "ServiceAdr": "http://esb.spdbbiz.com:7603/services/S120021484",
            "ServiceAction": "embedding_service",
            "ApiName": "bge-m3-fengxian-new"
        },
        "index_config": [
            {
                "index_name": "faq_index1",
                "top_k": 5
            },
            {
                "index_name": "faq_index2",
                "top_k": 10
            }
        ],
        "confidence_threshold": 0.9
    }

    print("FAQ检索算子测试结果：")
    result = run(demo_input)
    print(json.dumps(result, ensure_ascii=False, indent=2))