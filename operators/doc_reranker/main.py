# -*- coding: utf-8 -*-

import json
from typing import List, Dict, Any
from log import logger
from response import ResMsg, ResponseCode, ResponseMessage
from operators.doc_reranker.core import call_rerank_api


def run(inputs: Dict[str, Any]):
    """
    Run the doc_reranker operator with input JSON dict.
    """
    resp = ResMsg()

    try:
        query: str = inputs.get("query", "")
        candidate_docs: List[Dict[str, Any]] = inputs.get("candidate_docs") or []
        rerank_service: Dict[str, str] = inputs.get("rerank_service") or {}
        top_k: int = inputs.get("top_k", 5)

        # 参数校验
        if not query or not candidate_docs or not rerank_service:
            logger.error("Parameter validation failed")
            resp.update(
                code=ResponseCode.PARAM_FAIL,
                msg=ResponseMessage.PARAM_FAIL,
                data={"reranked_docs": []}
            )
            return resp.data

        # === Step 1: 调用 Rerank 服务 ===
        scores = call_rerank_api(rerank_service, query, candidate_docs)

        # === Step 2：绑定分数 ===
        if len(scores) != len(candidate_docs):
            logger.error(f"Score count mismatch: {len(scores)} != {len(candidate_docs)}")
            raise Exception("Rerank API returned incomplete scores")

        for doc, score in zip(candidate_docs, scores):
            doc["rerank_score"] = score

        # === Step 3：补齐防御机制 ===
        for doc in candidate_docs:
            doc.setdefault("rerank_score", 0.0)

        # === Step 4：排序并截取 ===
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
        "query": "信用卡被冻结后怎么解除？",
        "candidate_docs": [
            {
                "doc_id": "doc_3421",
                "content": "信用卡被冻结通常是由于风险监控触发，可通过拨打客服热线或前往营业网点核验身份后解除。",
                "source_file": "信用卡风险管理办法.pdf"
            },
            {
                "doc_id": "doc_1187",
                "content": "当信用卡出现异常交易或长时间未激活时，会被冻结。可通过手机银行进行在线申请解冻。",
                "source_file": "手机银行使用指引.docx"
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
