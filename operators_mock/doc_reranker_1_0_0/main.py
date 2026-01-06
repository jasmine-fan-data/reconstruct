# -*- coding: utf-8 -*-

import json
from typing import Dict, Any, List
from log import logger
from response import ResponseCode, ResponseMessage
from core import rerank_documents


def build_effective_query(
        rewritten_query: str,
        expanded_queries: List[str],
        messages: List[Dict[str, str]]
) -> str:
    """
    构造最终用于重排序的query，优先级：
    1. rewritten_query
    2. expanded_queries[0]
    3. messages 中最后一条 user 的 content
    """
    if rewritten_query:
        return rewritten_query

    if expanded_queries:
        return expanded_queries[0]

    user_text = ""
    for msg in reversed(messages):
        if msg.get("role") == "user":
            user_text = msg.get("content", "")
            break

    if user_text:
        return user_text

    raise ValueError("无法从 inputs 中解析出有效的 query")


def run(inputs: Dict[str, Any]):
    """
    doc_reranker 算子入口，输入输出需与 operator.yml 保持一致。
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

        # 处理 candidate_docs 格式转换
        candidate_docs_input = inputs.get("candidate_docs", [])
        candidate_docs = []
        for doc in candidate_docs_input:
            if isinstance(doc, dict):
                candidate_docs.append(doc)
            else:
                # 如果是其他格式，尝试简单转换
                candidate_docs.append({
                    "content_no": str(doc) if doc else "",
                    "content": "",
                    "metadata": {}
                })

        rerank_service = inputs.get("rerank_service", {})
        top_k = inputs.get("top_k", 5)

        # 参数校验
        if not messages or not candidate_docs or not rerank_service:
            logger.error("doc_reranker 参数校验失败：messages/candidate_docs/rerank_service 不能为空")
            return {
                "code": ResponseCode.PARAM_FAIL,
                "msg": ResponseMessage.PARAM_FAIL,
                "data": {}
            }

        # 构造有效查询
        query = build_effective_query(rewritten_query, expanded_queries, messages)
        logger.info(f"重排序查询: '{query[:50]}...'")

        # 调用重排序函数
        reranked_docs = rerank_documents(
            query=query,
            candidate_docs=candidate_docs,
            rerank_service=rerank_service,
            top_k=top_k
        )

        return {
            "code": ResponseCode.SUCCESS,
            "msg": ResponseMessage.SUCCESS,
            "data": {
                "candidate_docs": reranked_docs
            }
        }

    except Exception as e:
        logger.exception("doc_reranker run() 内发生业务异常")
        return {
            "code": ResponseCode.BUSINESS_FAIL,
            "msg": ResponseMessage.BUSINESS_FAIL,
            "data": {}
        }


if __name__ == "__main__":
    # 测试用例：符合规范格式的输入
    demo_input = {
        "messages": [
            {
                "role": "user",
                "content": "信用卡被冻结后怎么解除？"
            }
        ],
        "rewritten_query": "信用卡被冻结后怎么解除？",
        "expanded_queries": [
            {"query": "信用卡为什么会被冻结？如何解冻？"},
            {"query": "信用卡被暂停使用怎么办？"}
        ],
        "candidate_docs": [
            {
                "retriever_from": "emb_res",
                "content_no": "doc_3422",
                "content": "信用卡被冻结通常是由于风险监控触发，可通过拨打客服热线或前往营业网点进行身份核验后解除。",
                "score": 0.86,
                "metadata": {
                    "doc_id": "doc_3422",
                    "name": "信用卡风险管理办法.pdf",
                    "corpus": "信用卡被冻结通常是由于风险监控机制触发。遇到此类情况，可拨打官方客服热线或携带身份证亲赴营业网点进行身份核验，以解除冻结状态。",
                    "sharing_scope": "面向员工知识",
                    "department": "风险管理部门",
                    "knowledge_field": "风险管理",
                    "knowledge_type": "政策文件",
                    "knowledge_column": "信用卡业务",
                    "type": "doc",
                    "is_valid": "有效",
                    "datetime": "2024-01-15 10:30:00"
                }
            },
            {
                "retriever_from": "text_res",
                "content_no": "doc_3421",
                "content": "若信用卡因异常交易或长时间未激活而被冻结，可通过手机银行自助申请解冻，操作流程详见本指引。",
                "score": 0.704,
                "metadata": {
                    "doc_id": "doc_3421",
                    "name": "手机银行使用指引.docx",
                    "corpus": "若信用卡因异常交易或长时间未激活而被冻结，可通过手机银行自助申请解冻，操作流程详见本指引。",
                    "sharing_scope": "面向客户知识",
                    "department": "电子银行部",
                    "knowledge_field": "操作指南",
                    "knowledge_type": "使用手册",
                    "knowledge_column": "手机银行",
                    "type": "faq",
                    "is_valid": "有效",
                    "datetime": "2024-02-20 14:15:00"
                }
            }
        ],
        "rerank_service": {
            "ModelSDKUrl": "http://21.64.210.175/api/esf/gateway",
            "SourceSysId": "05600004",
            "ConsumerId": "10890001",
            "ServiceAdr": "http://esb.spdbbiz.com:7603/services/S120021484",
            "ServiceAction": "rerank_service",
            "ApiName": "bge-rerank-fengxian-new"
        },
        "top_k": 5
    }

    print("文档重排序算子测试结果：")
    result = run(demo_input)
    print(json.dumps(result, ensure_ascii=False, indent=2))