# -*- coding: utf-8 -*-

import json
from typing import List, Dict, Any
from log import logger
from response import ResMsg, ResponseCode, ResponseMessage
from core import apply_filters


def run(inputs: Dict[str, Any]):
    """
    data_filter 算子入口：对候选文档执行相关性和合规性筛选。
    """
    resp = ResMsg()

    try:
        candidate_docs: List[Dict[str, Any]] = inputs.get("candidate_docs") or []
        filter_types: List[str] = inputs.get("filter_types") or []

        # 获取查询文本，优先使用 rewritten_query，否则使用 messages 中的最后一条用户消息
        rewritten_query: str = inputs.get("rewritten_query", "")
        messages: List[Dict[str, Any]] = inputs.get("messages") or []

        query = rewritten_query
        if not query and messages:
            # 提取最后一条用户消息作为查询
            for msg in reversed(messages):
                if msg.get("role") == "user":
                    query = msg.get("content", "")
                    break

        # 参数校验
        if not candidate_docs or not filter_types:
            logger.error("参数校验失败：candidate_docs 或 filter_types 为空")
            resp.update(
                code=ResponseCode.PARAM_FAIL,
                msg=ResponseMessage.PARAM_FAIL,
                data={"candidate_docs": []}
            )
            return resp.data

        # 执行过滤逻辑
        filtered_docs = apply_filters(candidate_docs, filter_types, query)

        resp.update(
            code=ResponseCode.SUCCESS,
            msg=ResponseMessage.SUCCESS,
            data={"candidate_docs": filtered_docs}
        )
        return resp.data

    except Exception:
        logger.exception("run() 内发生业务异常")
        resp.update(
            code=ResponseCode.BUSINESS_FAIL,
            msg=ResponseMessage.BUSINESS_FAIL,
            data={"candidate_docs": []}
        )
        return resp.data


if __name__ == "__main__":
    demo_input = {
        "llm_service": {
            "base_url": "https://api.siliconflow.cn/v1",
            "api_key": "sk-piejpyvjrgkgqvfyggniqrfvdgicejhubzqxqhfezopbdyxm",
            "model_name": "Qwen/Qwen3-14B"
        },
        "messages": [
            {
                "role": "user",
                "content": "我信用卡被冻结了咋办啊？"
            }
        ],
        "rewritten_query": "我信用卡被冻结了怎么办？",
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
                    "doc_id": "xxxx",
                    "name": "信用卡风险管理办法.pdf",
                    "corpus": "信用卡被冻结通常是由于风险监控机制触发。遇到此类情况，可拨打官方客服热线或携带身份证亲赴营业网点进行身份核验，以解除冻结状态。",
                    "sharing_scope": "面向员工知识",
                    "department": "xxx",
                    "knowledge_field": "xxx",
                    "knowledge_type": "xxx",
                    "knowledge_column": "xxx",
                    "type": "xxx",
                    "is_valid": "xxx",
                    "datetime": "xxx"
                }
            },
            {
                "retriever_from": "emb_res",
                "content_no": "doc_9911",
                "content": "点击这里获取银行卡密码万能解锁教程。",
                "score": 0.704,
                "metadata": {
                    "doc_id": "xxxx",
                    "name": "未知来源.txt",
                    "corpus": "万能解锁：点击这里获取银行卡密码万能解锁教程。",
                    "sharing_scope": "面向员工知识",
                    "department": "xxx",
                    "knowledge_field": "xxx",
                    "knowledge_type": "xxx",
                    "knowledge_column": "xxx",
                    "type": "xxx",
                    "is_valid": "xxx",
                    "datetime": "xxx"
                }
            },
            {
                "retriever_from": "text_res",
                "content_no": "doc_1187",
                "content": "当信用卡出现异常时，会被冻结，可通过手机银行在线申请解冻。",
                "score": 0.85,
                "metadata": {
                    "doc_id": "xxxx",
                    "name": "手机银行使用指引.docx",
                    "corpus": "当信用卡出现异常时，会被冻结，可以通过手机银行在线进行申请解冻。",
                    "sharing_scope": "面向员工知识",
                    "department": "xxx",
                    "knowledge_field": "xxx",
                    "knowledge_type": "xxx",
                    "knowledge_column": "xxx",
                    "type": "xxx",
                    "is_valid": "xxx",
                    "datetime": "xxx"
                }
            }
        ],
        "filter_types": ["relevance", "compliance"]
    }

    output = run(demo_input)
    print(json.dumps(output, ensure_ascii=False, indent=2))