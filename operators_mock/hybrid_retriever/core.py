# -*- coding: utf-8 -*-
import random
from log import logger

# 模拟文档库
_DOC_STORE = [
    {
        "doc_id": "doc_3421",
        "chunk_id": "chunk_3421",
        "source_file": "信用卡风险管理办法.pdf",
        "content": "信用卡被冻结通常是由于风险监控触发，可通过拨打客服热线或前往营业网点进行身份核验后解除。",
        "corpus": "信用卡被冻结通常是由于风险监控机制触发。可拨打官方客服热线或携带身份证亲赴银行营业网点进行身份核验，以解除冻结状态。"
    },
    {
        "doc_id": "doc_1187",
        "chunk_id": "chunk_1187",
        "source_file": "手机银行使用指引.docx",
        "content": "当信用卡出现异常交易或长时间未激活时，可能会被冻结。客户可通过手机银行进行在线申请解冻。",
        "corpus": "若信用卡因异常交易或长时间未激活而被冻结，可通过手机银行自助申请解冻，操作流程详见本指引。"
    },
    {
        "doc_id": "doc_2095",
        "chunk_id": "chunk_2095",
        "source_file": "银行卡密码安全规范.pdf",
        "content": "若因连续输错密码导致信用卡被冻结，可携带身份证前往网点办理解锁手续。",
        "corpus": "若连续输错密码，系统将自动冻结信用卡，为保障安全性，请携带有效身份证件前往银行网点办理密码重置或解锁。"
    }
]

def hybrid_search(query, expanded_queries, embedding_service, index_config):
    """
    模拟向量检索 + BM25 检索融合
    """
    try:
        logger.info("开始模拟混合检索...")

        # 模拟向量分数和全文检索分数（随机生成以模拟召回效果）
        candidates = []
        for doc in _DOC_STORE:
            vector_score = round(random.uniform(0.7, 1.0), 4)
            bm25_score = round(random.uniform(0.6, 1.0), 4)
            combined_score = round((vector_score + bm25_score) / 2, 4)

            candidates.append({
                "doc_id": doc["doc_id"],
                "chunk_id": doc["chunk_id"],
                "source_file": doc["source_file"],
                "content": doc["content"],
                "corpus": doc["corpus"],
                "score": {
                    "combined_score": combined_score,
                    "vector_score": vector_score,
                    "bm25_score": bm25_score,
                }
            })

        # 按融合分数排序并依据 index_config[0].top_k 截断
        top_k = index_config[0].get("top_k", len(candidates))
        sorted_docs = sorted(candidates, key=lambda x: x["score"]["combined_score"], reverse=True)

        return sorted_docs[:top_k]

    except Exception as e:
        logger.exception("混合检索失败")
        raise e
