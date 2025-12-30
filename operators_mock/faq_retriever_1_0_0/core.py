# -*- coding: utf-8 -*-

import numpy as np
import hashlib
from typing import List, Dict, Any
from .log import logger

# 模拟 FAQ 数据 - 更新数据结构以匹配规范
_FAQ_DATA = [
    {
        "retriever_from":"faq_res",
        "doc_id": "doc_3421",
        "question": "银行卡密码忘了怎么办？",
        "answer": "请携带身份证前往任意营业网点办理密码重置。",
        "source_file": "银行卡业务指南.pdf",
        "corpus": "若忘记银行卡密码，为保障账户安全，请携带本人有效身份证件前往任意银行营业网点办理密码重置手续。",
        "metadata": {
            "sharing_scope": "面向客户知识",
            "department": "个人银行部",
            "knowledge_field": "账户管理",
            "knowledge_type": "操作指南",
            "knowledge_column": "密码管理",
            "type": "PDF文档",
            "is_valid": "有效",
            "datetime": "2024-01-10 09:30:00"
        }
    },
    {
        "retriever_from": "faq_res",
        "doc_id": "doc_1187",
        "question": "银行卡密码记不清了怎么办？",
        "answer": "银行卡密码可通过手机银行安全中心进行重置。",
        "source_file": "手机银行操作手册.docx",
        "corpus": "若记不清银行卡密码，可通过登录手机银行APP，进入安全中心功能，按照指引完成密码重置操作。",
        "metadata": {
            "sharing_scope": "面向客户知识",
            "department": "电子银行部",
            "knowledge_field": "数字银行",
            "knowledge_type": "使用手册",
            "knowledge_column": "自助服务",
            "type": "Word文档",
            "is_valid": "有效",
            "datetime": "2024-02-15 14:20:00"
        }
    },
    {
        "retriever_from": "faq_res",
        "doc_id": "doc_2095",
        "question": "银行卡密码忘了咋办？",
        "answer": "忘记银行卡密码时，可前往柜台办理重置手续。",
        "source_file": "柜台服务规范.pdf",
        "corpus": "若忘记银行卡密码，客户可前往银行柜台，出示有效身份证件，由柜员协助办理密码重置业务。",
        "metadata": {
            "sharing_scope": "面向员工知识",
            "department": "运营管理部",
            "knowledge_field": "柜面服务",
            "knowledge_type": "服务规范",
            "knowledge_column": "账户服务",
            "type": "PDF文档",
            "is_valid": "有效",
            "datetime": "2024-03-05 11:10:00"
        }
    }
]


def get_embedding(text: str, embedding_service: Dict[str, Any]) -> np.ndarray:
    """
    调用 embedding_service 获取文本向量。
    使用确定性方法生成向量，确保相同文本得到相同向量。
    """
    try:
        # 使用文本的hash作为随机种子，确保相同文本得到相同向量
        text_hash = hashlib.md5(text.encode('utf-8')).hexdigest()
        seed = int(text_hash[:8], 16) % 10000

        np.random.seed(seed)

        # 生成768维向量
        vector = np.random.randn(768)

        # 归一化
        norm = np.linalg.norm(vector)
        if norm > 0:
            vector = vector / norm

        logger.debug(f"生成文本向量: '{text[:30]}...'")
        return vector

    except Exception as e:
        logger.error(f"获取embedding失败: {e}")
        # 返回单位向量作为fallback
        return np.ones(768) / np.sqrt(768)


def cosine_similarity(vec1: np.ndarray, vec2: np.ndarray) -> float:
    """计算余弦相似度"""
    norm1 = np.linalg.norm(vec1)
    norm2 = np.linalg.norm(vec2)
    if norm1 == 0 or norm2 == 0:
        return 0.0

    dot_product = np.dot(vec1, vec2)
    similarity = dot_product / (norm1 * norm2)

    # 限制在[-1, 1]范围内
    similarity = max(-1.0, min(1.0, similarity))

    return similarity


def calculate_semantic_similarity(query: str, faq_question: str) -> float:
    """
    计算语义相似度，包含文本相似度特征和向量相似度
    """
    # 1. 计算文本相似度特征
    text_similarity = 0.0

    # 关键词匹配加分
    keywords = ["银行卡", "密码", "忘记", "忘了", "怎么办", "重置", "设置", "修改"]
    query_keywords = sum(1 for kw in keywords if kw in query)
    faq_keywords = sum(1 for kw in keywords if kw in faq_question)
    keyword_overlap = min(query_keywords, faq_keywords) / max(len(keywords), 1)

    # 相同词汇重叠
    query_words = set(query)
    faq_words = set(faq_question)
    word_overlap = len(query_words.intersection(faq_words)) / max(len(query_words.union(faq_words)), 1)

    text_similarity = 0.6 * keyword_overlap + 0.4 * word_overlap

    # 2. 生成向量并计算余弦相似度
    # 模拟向量服务
    np.random.seed(hash(query) % 10000)
    query_vector = get_embedding(query, {})

    np.random.seed(hash(faq_question) % 10000)
    faq_vector = get_embedding(faq_question, {})

    vector_similarity = cosine_similarity(query_vector, faq_vector)

    # 3. 综合得分：70%向量相似度 + 30%文本相似度
    # 归一化到[0.6, 1.0]范围，确保得分较高
    raw_score = 0.7 * vector_similarity + 0.3 * text_similarity

    # 归一化处理：确保得分在合理范围内
    # 最小得分0.6，最大得分1.0
    normalized_score = 0.6 + 0.4 * (raw_score + 1) / 2  # 将[-1,1]映射到[0.6,1.0]

    # 4. 如果问题几乎相同，给予更高分数
    if query == faq_question:
        normalized_score = 0.98
    elif query in faq_question or faq_question in query:
        normalized_score = max(normalized_score, 0.92)

    # 确保得分在[0.6, 1.0]范围内
    return max(0.6, min(1.0, normalized_score))


def build_effective_query(
        rewritten_query: str,
        expanded_queries: List[str],
        messages: List[Dict[str, str]]
) -> str:
    """
    构造最终用于 embedding 的 query，优先级：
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


def match_faq(
        rewritten_query: str,
        expanded_queries: List[str],
        messages: List[Dict[str, str]],
        embedding_service: Dict[str, Any],
        top_k: int
) -> List[Dict[str, Any]]:
    """
    使用 embedding_service 对本地模拟 FAQ 做语义匹配，返回 candidates 列表。
    返回格式符合规范要求
    """
    logger.info("开始进行 FAQ 模拟检索（本地数据 + embedding）...")

    try:
        # 获取有效 query 文本
        query_text = build_effective_query(rewritten_query, expanded_queries, messages)
        logger.info(f"有效查询文本: {query_text}")

        candidates: List[Dict[str, Any]] = []
        for item in _FAQ_DATA:
            # 计算语义相似度（包含归一化处理）
            score = calculate_semantic_similarity(query_text, item["question"])

            # 构造候选结果（符合规范格式）
            candidate = {
                "retriever_from": item["retriever_from"],
                "content_no": item["doc_id"],  # 使用doc_id作为内容编号
                "content": f"问题：{item['question']}\n答案：{item['answer']}",
                "score": round(score, 4),  # 四舍五入保留4位小数
                "metadata": {
                    "doc_id": item["doc_id"],
                    "name": item["source_file"],
                    "corpus": item["corpus"],
                    "sharing_scope": item["metadata"]["sharing_scope"],
                    "department": item["metadata"]["department"],
                    "knowledge_field": item["metadata"]["knowledge_field"],
                    "knowledge_type": item["metadata"]["knowledge_type"],
                    "knowledge_column": item["metadata"]["knowledge_column"],
                    "type": item["metadata"]["type"],
                    "is_valid": item["metadata"]["is_valid"],
                    "datetime": item["metadata"]["datetime"]
                }
            }
            candidates.append(candidate)

        # 按得分排序取 top_k
        candidates = sorted(candidates, key=lambda x: x["score"], reverse=True)[:top_k]

        logger.info(f"FAQ检索完成，返回 {len(candidates)} 个候选结果")
        logger.info(f"最高得分: {candidates[0]['score'] if candidates else 0}")

        return candidates

    except Exception as e:
        logger.exception("FAQ匹配失败")
        raise e


def extract_answer_from_content(content: str) -> str:
    """
    从 content 字段中解析出答案部分。
    content 格式类似： "问题：xxx\n答案：yyy"
    """
    marker = "答案："
    lines = content.split("\n")
    for line in lines:
        if line.startswith(marker):
            return line[len(marker):].strip()

    return content