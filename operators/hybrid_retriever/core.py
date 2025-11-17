import numpy as np
import requests
from log import logger
from math import log
from collections import Counter
import jieba


# 模拟文档库
_DOC_STORE = [
    {
        "doc_id": "doc_3421",
        "source_file": "信用卡风险管理办法.pdf",
        "content": "信用卡被冻结通常是由于风险监控触发，可通过拨打客服热线或前往营业网点进行身份核验后解除。"
    },
    {
        "doc_id": "doc_1187",
        "source_file": "手机银行使用指引.docx",
        "content": "当信用卡出现异常交易或长时间未激活时，可能会被冻结。客户可通过手机银行进行在线申请解冻。"
    },
    {
        "doc_id": "doc_2095",
        "source_file": "银行卡密码安全规范.pdf",
        "content": "若因连续输错密码导致信用卡被冻结，可携带身份证前往网点办理解锁手续。"
    },
    {
        "doc_id": "doc_6666",
        "source_file": "信用卡额度提升指南.docx",
        "content": "客户可通过消费、还款等良好行为申请信用卡额度提升。"
    }
]


# --- 向量检索部分 ---
def get_embedding(text, llm_service):
    url = llm_service["base_url"].rstrip("/") + "/embeddings"
    payload = {
        "model": llm_service.get("embed_model", "BAAI/bge-m3"),
        "input": [text]
    }
    headers = {
        "Authorization": "Bearer " + llm_service["api_key"],
        "Content-Type": "application/json"
    }

    r = requests.post(url, headers=headers, json=payload, timeout=30)

    if r.status_code != 200:
        logger.error(f"Embedding 请求失败: {r.text}")
        raise Exception(r.text)

    return np.array(r.json()["data"][0]["embedding"])


def cosine_similarity(vec1, vec2):
    return float(np.dot(vec1, vec2) / (np.linalg.norm(vec1) * np.linalg.norm(vec2)))


def vector_search(query_embedding, docs, llm_service):
    scores = []
    for doc in docs:
        doc_emb = get_embedding(doc["content"], llm_service)
        score = cosine_similarity(query_embedding, doc_emb)
        scores.append({"doc_id": doc["doc_id"], "score": score})
    return scores


# --- 全文检索部分模拟 ---
def bm25_score(query, doc):
    k1 = 1.5
    b = 0.75
    doc_tokens = list(jieba.cut(doc))
    doc_len = len(doc_tokens)
    avg_doc_len = 20
    term_freq = Counter(doc_tokens)

    score = 0.0
    for term in jieba.cut(query):
        freq = term_freq.get(term, 0)
        idf = log(1 + (len(_DOC_STORE) - 1) / (freq + 1))
        score += idf * (freq * (k1 + 1) / (freq + k1 * (1 - b + b * doc_len / avg_doc_len)))
    return score


def bm25_search(query, docs):
    scores = []
    for doc in docs:
        score = bm25_score(query, doc["content"])
        scores.append({"doc_id": doc["doc_id"], "score": score})
    return scores


# --- 混合召回+融合 ---
def hybrid_search(query, expanded_queries, llm_service, top_k=10):
    try:
        logger.info("开始混合检索...")

        all_docs = _DOC_STORE

        # 向量召回：query + expanded_queries 的平均 embedding
        embeddings = [get_embedding(query, llm_service)]
        if expanded_queries:
            embeddings += [get_embedding(q, llm_service) for q in expanded_queries]
        avg_query_emb = np.mean(embeddings, axis=0)

        vec_scores = vector_search(avg_query_emb, all_docs, llm_service)
        bm25_scores = bm25_search(query, all_docs)

        # 归一化各自分数
        vec_norm = {item["doc_id"]: item["score"] for item in vec_scores}
        bm25_norm = {item["doc_id"]: item["score"] for item in bm25_scores}

        # 融合打分：包含 vector、bm25 和最终 combined
        combined_scores = []
        for doc in all_docs:
            doc_id = doc["doc_id"]
            vector_score = vec_norm.get(doc_id, 0)
            bm25_score = bm25_norm.get(doc_id, 0)
            combined_score = (vector_score + bm25_score) / 2

            combined_scores.append({
                "doc_id": doc_id,
                "source_file": doc["source_file"],
                "content": doc["content"],
                "score": {
                    "combined_score": round(combined_score, 4),
                    "vector_score": round(vector_score, 4),
                    "bm25_score": round(bm25_score, 4)
                }
            })

        # 按融合得分排序，输出 top_k
        return sorted(combined_scores, key=lambda x: x["score"]["combined_score"], reverse=True)[:top_k]

    except Exception as e:
        logger.exception("混合检索失败")
        raise e
