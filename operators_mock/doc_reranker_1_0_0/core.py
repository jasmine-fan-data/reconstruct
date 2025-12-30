# -*- coding: utf-8 -*-

import random
from typing import List, Dict, Any
from .log import logger


def calculate_rerank_score(query: str, doc_content: str, doc_type: str = "doc") -> float:
    """
    模拟Rerank模型计算文档相关性得分
    实际应调用Rerank服务，这里使用模拟逻辑
    """
    try:
        # 基础得分
        base_score = 0.5

        # 关键词匹配加分
        keywords = query.split()
        content_words = doc_content.lower()

        keyword_hits = sum(1 for kw in keywords if kw.lower() in content_words)
        keyword_bonus = min(keyword_hits * 0.1, 0.3)  # 最多加0.3分

        # FAQ文档通常得分更高
        type_bonus = 0.1 if doc_type == "faq" else 0.0

        # 内容长度调整：适中的内容长度得分更高
        content_len = len(doc_content)
        if 100 <= content_len <= 500:
            length_bonus = 0.05
        elif content_len < 50:
            length_bonus = -0.05
        else:
            length_bonus = 0.0

        # 随机波动（模拟模型的不确定性）
        random_fluctuation = random.uniform(-0.05, 0.05)

        # 计算最终得分
        final_score = base_score + keyword_bonus + type_bonus + length_bonus + random_fluctuation

        # 限制在[0, 1]范围内
        final_score = max(0.0, min(1.0, final_score))

        logger.debug(f"Rerank计算 - 查询: '{query[:30]}...', 得分: {final_score:.4f}")
        return round(final_score, 4)

    except Exception as e:
        logger.error(f"计算Rerank得分失败: {e}")
        return 0.5  # 返回默认得分


def rerank_documents(
        query: str,
        candidate_docs: List[Dict[str, Any]],
        rerank_service: Dict[str, Any],
        top_k: int
) -> List[Dict[str, Any]]:
    """
    对候选文档进行重排序
    返回格式符合规范要求
    """
    try:
        logger.info(f"开始文档重排序，查询: '{query[:50]}...'")
        logger.info(f"候选文档数量: {len(candidate_docs)}, top_k: {top_k}")

        # 记录Rerank服务配置（模拟日志）
        logger.info(f"Rerank服务配置: {rerank_service.get('ApiName', 'unknown')}")

        reranked_docs = []

        for doc in candidate_docs:
            # 提取文档内容
            doc_content = doc.get("content", "")
            # 提取文档类型
            metadata = doc.get("metadata", {})
            doc_type = metadata.get("type", "doc")

            # 计算Rerank得分
            rerank_score = calculate_rerank_score(query, doc_content, doc_type)

            # 构造重排序后的文档（保持原有结构，添加/更新得分）
            reranked_doc = {
                "retriever_from":doc.get("retriever_from", ""),
                "content_no": doc.get("content_no", ""),
                "content": doc_content,
                "score": rerank_score,  # 使用重排得分
                "metadata": metadata
            }

            reranked_docs.append(reranked_doc)

        # 按重排得分降序排序
        reranked_docs.sort(key=lambda x: x.get("score", 0), reverse=True)

        # 截取top_k个结果
        result = reranked_docs[:top_k]

        logger.info(f"重排序完成，返回 {len(result)} 个文档")
        logger.info(f"最高得分: {result[0].get('score', 0) if result else 0:.4f}")

        return result

    except Exception as e:
        logger.exception("文档重排序失败")
        raise e