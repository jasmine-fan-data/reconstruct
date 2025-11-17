import numpy as np
import requests
from log import logger


_FAQ_DATA = [
    {
        "faq_id": "FAQ_00012",
        "answer": "请携带身份证前往任意营业网点办理密码重置。",
        "question": "银行卡密码忘了怎么办？"
    },
    {
        "faq_id": "FAQ_00457",
        "answer": "可以通过手机银行重置银行卡密码。",
        "question": "银行卡密码如何在手机银行修改？"
    },
    {
        "faq_id": "FAQ_00103",
        "answer": "如果忘记银行卡密码，可在柜台办理重置手续。",
        "question": "银行卡密码忘记了，怎么办？"
    },
    {
        "faq_id": "FAQ_00999",
        "answer": "请核对账户信息再次尝试。",
        "question": "登录失败怎么办？"
    }
]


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

    # 返回 embedding 向量
    return np.array(r.json()["data"][0]["embedding"])


def cosine_similarity(vec1, vec2):
    return float(np.dot(vec1, vec2) / (np.linalg.norm(vec1) * np.linalg.norm(vec2)))


def match_faq(query, expanded_queries, llm_service, top_k=5):
    try:
        logger.info("开始进行 FAQ 模拟检索...")

        # 获取输入查询们的 embedding 并取平均（简单聚合策略）
        embeddings = [get_embedding(query, llm_service)]
        if expanded_queries:
            embeddings += [get_embedding(q, llm_service) for q in expanded_queries]

        query_emb = np.mean(embeddings, axis=0)

        # 遍历本地 FAQ 库，计算与每个 faq.question 的相似度
        candidates = []
        for item in _FAQ_DATA:
            faq_emb = get_embedding(item["question"], llm_service)
            score = cosine_similarity(query_emb, faq_emb)
            candidates.append({
                "faq_id": item["faq_id"],
                "answer": item["answer"],
                "score": score
            })

        # 排序后返回 top_k
        candidates = sorted(candidates, key=lambda x: x["score"], reverse=True)[:top_k]
        return candidates

    except Exception as e:
        logger.exception("FAQ 匹配失败")
        raise e
