# -*- coding: utf-8 -*-

import json
from typing import Dict, Any, List

from log import logger
from response import ResMsg, ResponseCode, ResponseMessage
from operators.faq_retriever.core import (
    match_faq,
    extract_answer_from_content,
)


def run(inputs: Dict[str, Any]):
    """
    faq_retriever 算子入口。

    文档规范输入字段：
    - rewritten_query: string (optional)
    - expanded_queries: array (optional)
    - messages: array (required)
    - vector_store: json (required, 这里保留但不使用，模拟场景可忽略)
    - index_config: json (required，包含 index_name / top_k)
    - confidence_threshold: float (optional, default 0.9)
    - embedding_service: json (required)
    """
    resp = ResMsg()

    try:
        messages: List[Dict[str, Any]] = inputs.get("messages") or []
        rewritten_query: str = inputs.get("rewritten_query", "")
        expanded_queries: List[str] = inputs.get("expanded_queries") or []
        vector_store: Dict[str, Any] = inputs.get("vector_store") or {}  # 保留但不使用
        index_config: List[Dict[str, Any]] = inputs.get("index_config") or []
        embedding_service: Dict[str, Any] = inputs.get("embedding_service") or {}
        confidence_threshold: float = inputs.get("confidence_threshold", 0.9)

        # 参数校验（按文档要求 messages / index_config / embedding_service 必须有）
        if not messages or not index_config or not embedding_service:
            logger.error("faq_retriever 参数校验失败：messages/index_config/embedding_service 不能为空")
            resp.update(
                code=ResponseCode.PARAM_FAIL,
                msg=ResponseMessage.PARAM_FAIL,
                data={}
            )
            return resp.data

        # 这里不真正使用 vector_store / index_name，只做模拟，所以取一个最大 top_k 即可
        top_k = max([cfg.get("top_k", 5) for cfg in index_config]) if index_config else 5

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
            if best.get("score", 0.0) >= confidence_threshold:
                hit = True
                faq_id = best.get("doc_id", "")
                faq_answer = extract_answer_from_content(best.get("content", ""))

        resp.update(
            code=ResponseCode.SUCCESS,
            msg=ResponseMessage.SUCCESS,
            data={
                "hit": hit,
                "faq_id": faq_id,
                "faq_answer": faq_answer,
                "candidates": candidates
            }
        )
        return resp.data

    except Exception:
        logger.exception("faq_retriever run() 内发生业务异常")
        resp.update(
            code=ResponseCode.BUSINESS_FAIL,
            msg=ResponseMessage.BUSINESS_FAIL,
            data={}
        )
        return resp.data


if __name__ == "__main__":
    demo_input = {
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
            "如何重置银行卡密码？",
            "想不起来银行卡密码了",
            "银行卡密码怎么重新设置"
        ],
        "vector_store": {
            "host": "127.0.0.1",
            "port": 19530,
            "username": "root",
            "password": "xxxx",
            "token": "xxxx"
        },
        "embedding_service": {
            "base_url": "https://api.siliconflow.cn/v1",
            "api_key": "sk-piejpyvjrgkgqvfyggniqrfvdgicejhubzqxqhfezopbdyxm",
            "model_name": "BAAI/bge-m3"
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

    result = run(demo_input)
    print(json.dumps(result, ensure_ascii=False, indent=2))
