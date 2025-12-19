# -*- coding: utf-8 -*-

import random
from typing import List, Dict, Any
from .log import logger

# 模拟文档库 - 更新数据结构以匹配规范
_DOC_STORE = [
    {
        "doc_id": "doc_3421",
        "chunk_id": "chunk_3421",
        "source_file": "信用卡风险管理办法.pdf",
        "content": "信用卡被冻结通常是由于风险监控触发，可通过拨打客服热线或前往营业网点进行身份核验后解除。",
        "corpus": "信用卡被冻结通常是由于风险监控机制触发。可拨打官方客服热线或携带身份证亲赴银行营业网点进行身份核验，以解除冻结状态。",
        "metadata": {
            "sharing_scope": "面向员工知识",
            "department": "风险管理部门",
            "knowledge_field": "风险管理",
            "knowledge_type": "政策文件",
            "knowledge_column": "信用卡业务",
            "type": "PDF文档",
            "is_valid": "有效",
            "datetime": "2024-01-15 10:30:00"
        }
    },
    {
        "doc_id": "doc_1187",
        "chunk_id": "chunk_1187",
        "source_file": "手机银行使用指引.docx",
        "content": "当信用卡出现异常交易或长时间未激活时，可能会被冻结。客户可通过手机银行进行在线申请解冻。",
        "corpus": "若信用卡因异常交易或长时间未激活而被冻结，可通过手机银行自助申请解冻，操作流程详见本指引。",
        "metadata": {
            "sharing_scope": "面向客户知识",
            "department": "电子银行部",
            "knowledge_field": "操作指南",
            "knowledge_type": "使用手册",
            "knowledge_column": "手机银行",
            "type": "Word文档",
            "is_valid": "有效",
            "datetime": "2024-02-20 14:15:00"
        }
    },
    {
        "doc_id": "doc_2095",
        "chunk_id": "chunk_2095",
        "source_file": "银行卡密码安全规范.pdf",
        "content": "若因连续输错密码导致信用卡被冻结，可携带身份证前往网点办理解锁手续。",
        "corpus": "若连续输错密码，系统将自动冻结信用卡，为保障安全性，请携带有效身份证件前往银行网点办理密码重置或解锁。",
        "metadata": {
            "sharing_scope": "面向员工知识",
            "department": "安全合规部",
            "knowledge_field": "安全管理",
            "knowledge_type": "规范文件",
            "knowledge_column": "密码管理",
            "type": "PDF文档",
            "is_valid": "有效",
            "datetime": "2024-03-10 09:45:00"
        }
    }
]


def hybrid_search(query: str, expanded_queries: List[str],
                  embedding_service: Dict[str, Any],
                  index_config: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """
    模拟向量检索 + BM25 检索融合
    返回格式符合规范要求
    """
    try:
        logger.info(f"开始混合检索，查询: {query}")
        logger.info(f"扩展查询: {expanded_queries}")
        logger.info(f"索引配置: {index_config}")

        # 获取 top_k 配置
        top_k = 5
        if index_config and len(index_config) > 0:
            top_k = index_config[0].get("top_k", 5)

        candidates = []
        retrieval_sources = ["emb_res", "text_res"]

        for doc in _DOC_STORE:
            for source in retrieval_sources:
                # 模拟不同检索来源的得分
                if source == "emb_res":
                    relevance = round(random.uniform(0.8, 1.0), 4)
                else:
                    relevance = round(random.uniform(0.6, 0.9), 4)

                candidate = {
                    "retriever_from": source,
                    "content_no": doc["chunk_id"],
                    "content": doc["content"],
                    "relevance": relevance,
                    "metadata": {
                        "doc_id": doc["doc_id"],
                        "name": doc["source_file"],
                        "corpus": doc["corpus"],
                        "sharing_scope": doc["metadata"]["sharing_scope"],
                        "department": doc["metadata"]["department"],
                        "knowledge_field": doc["metadata"]["knowledge_field"],
                        "knowledge_type": doc["metadata"]["knowledge_type"],
                        "knowledge_column": doc["metadata"]["knowledge_column"],
                        "type": doc["metadata"]["type"],
                        "is_valid": doc["metadata"]["is_valid"],
                        "datetime": doc["metadata"]["datetime"]
                    }
                }
                candidates.append(candidate)

        # 按相关性得分排序
        sorted_candidates = sorted(candidates, key=lambda x: x["relevance"], reverse=True)

        # 截取 top_k 个结果
        result = sorted_candidates[:top_k]

        logger.info(f"检索完成，返回 {len(result)} 个候选文档")
        return result

    except Exception as e:
        logger.exception("混合检索失败")
        raise e