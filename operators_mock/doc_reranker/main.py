# -*- coding: utf-8 -*-

import json
from typing import List, Dict, Any

from log import logger
from response import ResMsg, ResponseCode, ResponseMessage
from operators.doc_reranker.core import call_rerank_api, build_query


def run(inputs: Dict[str, Any]):
    """
    重排序算子入口，对候选文档执行rerank处理。
    """
    resp = ResMsg()

    try:
        rewritten_query: str = inputs.get("rewritten_query", "")
        expanded_queries: List[str] = inputs.get("expanded_queries") or []
        messages: List[Dict[str, str]] = inputs.get("messages") or []
        candidate_docs: List[Dict[str, Any]] = inputs.get("candidate_docs") or []

        rerank_service: Dict[str, str] = inputs.get("rerank_service") or {}
        top_k: int = inputs.get("top_k", 5)

        # 参数校验
        if not candidate_docs or not rerank_service or not messages:
            resp.update(
                code=ResponseCode.PARAM_FAIL,
                msg=ResponseMessage.PARAM_FAIL,
                data={"reranked_docs": []}
            )
            return resp.data

        # 构造query：按优先级获取最佳重排用查询
        query = build_query(rewritten_query, expanded_queries, messages)

        # 调用Rerank服务获取评分
        scores = call_rerank_api(rerank_service, query, candidate_docs)

        # 给每个doc绑定得分
        if len(scores) != len(candidate_docs):
            raise ValueError("Rerank返回的分数数量与候选文档不匹配")

        for doc, score in zip(candidate_docs, scores):
            doc["rerank_score"] = round(score, 5)

        # 排序+取top_k
        sorted_docs = sorted(candidate_docs, key=lambda x: x["rerank_score"], reverse=True)
        reranked_docs = sorted_docs[:top_k]

        resp.update(
            code=ResponseCode.SUCCESS,
            msg=ResponseMessage.SUCCESS,
            data={"reranked_docs": reranked_docs}
        )
        return resp.data

    except Exception:
        logger.exception("run() 内发生业务异常")
        resp.update(
            code=ResponseCode.BUSINESS_FAIL,
            msg=ResponseMessage.BUSINESS_FAIL,
            data={"reranked_docs": []}
        )
        return resp.data


if __name__ == "__main__":
    demo_input = {
        "rewritten_query": "",
        "expanded_queries": [],
        "messages": [{"role": "user", "content": "信用卡被冻结后怎么解除？"}],
        "candidate_docs": [
            {
                "doc_id": "doc_3421",
                "chunk_id": "chunk_3421",
                "content": "信用卡被冻结通常是由于风险监控触发，可通过拨打客服热线或前往网点核验身份后解除。",
                "corpus": "信用卡被冻结通常是由于风险监控触发，可通过拨打客服热线或前往网点核验身份后解除。",
                "source_file": "信用卡风险管理办法.pdf",
                "type": "faq"
            },
            {
                "doc_id": "doc_1187",
                "chunk_id": "chunk_1187",
                "content": "当信用卡出现异常交易或未激活时，可能被冻结，可通过手机银行在线申请解冻。",
                "corpus": "当信用卡出现异常交易或未激活时，可能被冻结，可通过手机银行在线申请解冻。",
                "source_file": "手机银行使用指引.docx",
                "type": "doc"
            }
        ],
        "rerank_service": {
            "base_url": "https://api.siliconflow.cn/v1",
            "api_key": "sk-piejpyvjrgkgqvfyggniqrfvdgicejhubzqxqhfezopbdyxm",
            "model_name": "BAAI/bge-reranker-v2-m3"
        },
        "top_k": 2
    }
    print(json.dumps(run(demo_input), ensure_ascii=False, indent=2))