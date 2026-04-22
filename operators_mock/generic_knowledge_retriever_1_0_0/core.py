# -*- coding: utf-8 -*-

import json
import random
from typing import List, Dict, Any
from log import logger


# 模拟文档库 - 用于 mock 检索结果
_MOCK_DOC_STORE = [
    {
        "doc_id": "doc_3421",
        "chunk_id": "chunk_3421",
        "source_file": "信用卡风险管理办法.pdf",
        "content": "信用卡被冻结通常是由于风险监控触发，可通过拨打客服热线或前往营业网点进行身份核验后解除。",
        "corpus": "信用卡被冻结通常是由于风险监控机制触发。可拨打官方客服热线或携带身份证亲赴银行营业网点进行身份核验，以解除冻结状态。",
        "sharing_scope": "面向员工知识",
        "department": "风险管理部门",
        "knowledge_field": "风险管理",
        "knowledge_type": "政策文件",
        "is_valid": "有效",
        "datetime": "2024-01-15 10:30:00"
    },
    {
        "doc_id": "doc_1187",
        "chunk_id": "chunk_1187",
        "source_file": "手机银行使用指引.docx",
        "content": "当信用卡出现异常交易或长时间未激活时，可能会被冻结。客户可通过手机银行进行在线申请解冻。",
        "corpus": "若信用卡因异常交易或长时间未激活而被冻结，可通过手机银行自助申请解冻，操作流程详见本指引。",
        "sharing_scope": "面向客户知识",
        "department": "电子银行部",
        "knowledge_field": "操作指南",
        "knowledge_type": "使用手册",
        "is_valid": "有效",
        "datetime": "2024-02-20 14:15:00"
    },
    {
        "doc_id": "doc_2095",
        "chunk_id": "chunk_2095",
        "source_file": "银行卡密码安全规范.pdf",
        "content": "若因连续输错密码导致信用卡被冻结，可携带身份证前往网点办理解锁手续。",
        "corpus": "若连续输错密码，系统将自动冻结信用卡，为保障安全性，请携带有效身份证件前往银行网点办理密码重置或解锁。",
        "sharing_scope": "面向员工知识",
        "department": "安全合规部",
        "knowledge_field": "安全管理",
        "knowledge_type": "规范文件",
        "is_valid": "有效",
        "datetime": "2024-03-10 09:45:00"
    },
    {
        "doc_id": "doc_4521",
        "chunk_id": "chunk_4521",
        "source_file": "贷款利率政策说明.pdf",
        "content": "个人住房贷款利率根据LPR浮动，具体利率以签订合同时为准。",
        "corpus": "个人住房贷款利率采用LPR加点方式确定，利率会根据市场情况浮动调整，具体以贷款合同签订时的利率为准。",
        "sharing_scope": "面向客户知识",
        "department": "信贷部",
        "knowledge_field": "贷款业务",
        "knowledge_type": "政策文件",
        "is_valid": "有效",
        "datetime": "2024-04-01 11:00:00"
    }
]


def generic_search(
    query: str,
    expanded_queries: List[Dict[str, str]],
    vector_store: Dict[str, Any],
    embedding_service: Dict[str, Any],
    index_config: Dict[str, Any]
) -> Dict[str, Any]:
    """
    根据配置执行通用检索（Mock实现）

    Args:
        query: 检索查询文本
        expanded_queries: 扩展查询列表
        vector_store: 当前索引对应的向量库连接信息
        embedding_service: Embedding服务配置
        index_config: 单个索引的配置，包含：
            - index_name: 索引名称
            - top_k: 返回数量
            - threshold: 相似度阈值
            - retrieval_mode: 检索模式 (vector/fulltext/hybrid)
            - vector_field: 向量字段名（默认 feature）
            - text_field: 文本字段名（默认 content）
            - id_field: 主键字段名（默认 content_no）
            - remove_vector_field: 是否去除向量字段（默认 True）
            - filter_emb: 向量过滤条件表达式（默认空字符串）
            - filter_text: 全文过滤条件表达式（默认空字符串）

    Returns:
        {
            "index_name": str,
            "retrieval_mode": str,
            "count": int,
            "raw_results": List[Dict]  # 数组，每项包含 {"id": str, "relevance": float, "raw": str}
        }
    """
    index_name = index_config.get("index_name", "unknown")
    top_k = index_config.get("top_k", 5)
    threshold = index_config.get("threshold", 0.0)
    retrieval_mode = index_config.get("retrieval_mode", "vector")
    vector_field = index_config.get("vector_field", "feature")
    text_field = index_config.get("text_field", "content")
    id_field = index_config.get("id_field", "content_no")
    remove_vector_field = index_config.get("remove_vector_field", True)
    filter_emb = index_config.get("filter_emb", "")
    filter_text = index_config.get("filter_text", "")

    logger.info(f"开始检索索引: {index_name}")
    logger.info(f"向量库: {vector_store.get('TRS_DATABASE_DB', '')}")
    logger.info(f"检索模式: {retrieval_mode}, top_k: {top_k}, threshold: {threshold}")
    logger.info(f"查询: {query}")
    if retrieval_mode in ["vector", "hybrid"]:
        logger.info(f"向量字段: {vector_field}, 去除向量字段: {remove_vector_field}")
        if filter_emb:
            logger.info(f"向量过滤条件: {filter_emb}")
    if retrieval_mode in ["fulltext", "hybrid"]:
        logger.info(f"文本字段: {text_field}")
        if filter_text:
            logger.info(f"全文过滤条件: {filter_text}")
    if expanded_queries:
        logger.info(f"扩展查询数量: {len(expanded_queries)}")
    
    # Mock: 根据检索模式生成不同的结果
    results = []
    
    for doc in _MOCK_DOC_STORE:
        # Mock: 根据检索模式生成不同的分数
        if retrieval_mode == "vector":
            score = round(random.uniform(0.75, 0.98), 4)
            retriever_from = "vector"
        elif retrieval_mode == "fulltext":
            score = round(random.uniform(0.60, 0.90), 4)
            retriever_from = "fulltext"
        else:  # hybrid
            score = round(random.uniform(0.70, 0.95), 4)
            retriever_from = random.choice(["vector", "fulltext"])
        
        # 构建结果项 - 直接透传原始数据结构
        result_item = {
            "doc_id": doc["doc_id"],
            "chunk_id": doc["chunk_id"],
            "source_file": doc["source_file"],
            "content": doc["content"],
            "corpus": doc["corpus"],
            "score": score,
            "retriever_from": retriever_from,
            "sharing_scope": doc["sharing_scope"],
            "department": doc["department"],
            "knowledge_field": doc["knowledge_field"],
            "knowledge_type": doc["knowledge_type"],
            "is_valid": doc["is_valid"],
            "datetime": doc["datetime"]
        }
        if retrieval_mode in ["vector", "hybrid"]:
            result_item[vector_field] = [0.12, 0.34, 0.56, 0.78]
        results.append(result_item)
    
    # 按分数排序
    results = sorted(results, key=lambda x: x["score"], reverse=True)
    
    # 阈值过滤（算子侧）
    if threshold > 0:
        original_count = len(results)
        results = [r for r in results if r["score"] >= threshold]
        filtered_count = original_count - len(results)
        if filtered_count > 0:
            logger.info(f"阈值过滤: 过滤掉 {filtered_count} 条低于 {threshold} 的结果")
    
    # 截取 top_k
    results = results[:top_k]
    
    # 去除向量字段（算子侧）
    if remove_vector_field and retrieval_mode in ["vector", "hybrid"]:
        for item in results:
            item.pop(vector_field, None)

    logger.info(f"索引 {index_name} 检索完成，返回 {len(results)} 条结果")

    # 构建 raw_results 数组，每项包含 {"id": 主键值, "relevance": 相关度, "raw": 原始记录JSON字符串}
    raw_results = []
    for item in results:
        # 获取主键值
        item_id = item.get(id_field, item.get("doc_id", item.get("chunk_id", "")))

        # 获取相关度分数
        relevance = item.get("score", 0.0)

        # 构建原始记录（去除向量字段如果需要）
        raw_item = item.copy()
        if remove_vector_field and retrieval_mode in ["vector", "hybrid"]:
            raw_item.pop(vector_field, None)

        # 序列化为 JSON 字符串
        raw = json.dumps(raw_item, ensure_ascii=False)

        raw_results.append({
            "id": item_id,
            "relevance": relevance,
            "raw": raw
        })

    return {
        "index_name": index_name,
        "retrieval_mode": retrieval_mode,
        "count": len(raw_results),
        "raw_results": raw_results
    }
