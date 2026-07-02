# -*- coding: utf-8 -*-

import json
from typing import List, Dict, Any

from log import logger
from trs_select import execute_select, query_embedding
from hybaseapi import TRSRecord

def _parse_trs_result(
    raw_item:TRSRecord,
    retriever_from: str,
    id_field: str
) -> Dict[str, Any]:
    """解析 TRS 返回的单条原始结果，组装为结构化格式。"""
    raw_dict = {}

    column_map = raw_item.getColumnMap()
    if column_map:
        for col_name in column_map:
            try:
                value = raw_item.getString(col_name)
                raw_dict[col_name] = value
            except Exception as e:
                logger.warning(f"提取字段 {col_name} 失败: {e}")
                raw_dict[col_name] = None
    return {
        "id": raw_item.getString(id_field),
        "relevance": raw_item.getRelevance(),
        "retriever_from": retriever_from,
        "raw": raw_dict
    }


def _dedupe_by_id(results: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """
    按 id 字段去重，保留首次出现的记录（通常 relevance 更高的排在前面）。

    Args:
        results: 结构化结果列表，每项含 "id" 字段

    Returns:
        去重后的结果列表
    """
    seen = set()
    deduped = []
    for item in results:
        key = item.get("id") or id(item)
        if key not in seen:
            seen.add(key)
            deduped.append(item)
    return deduped


def _build_output_results(
    results: List[Dict[str, Any]],
    vector_field: str,
    remove_vector_field: bool
) -> List[Dict[str, Any]]:
    """
    将结构化结果列表转为最终输出的 raw_results 数组。

    每个元素为 {"id", "relevance", "raw"}，其中 raw 为该条表记录的 JSON 字符串。
    按需从 raw 中移除向量字段。

    Args:
        results: 结构化结果列表
        vector_field: 向量字段名（如 feature）
        remove_vector_field: 是否从 raw 中移除向量字段

    Returns:
        [{"id": str, "relevance": float, "raw": str}, ...]
    """
    arr = []
    for item in results:
        raw_record = dict(item["raw"])
        if remove_vector_field and vector_field in raw_record:
            raw_record.pop(vector_field, None)

        arr.append({
            "id": item["id"],
            "relevance": item["relevance"],
            "raw": json.dumps(raw_record, ensure_ascii=False)
        })
    return arr

def _rrf_merge(
    *ranked_lists: List[Dict[str, Any]],
    k: int = 60
) -> List[Dict[str, Any]]:
    """
    使用 RRF合并多路排序列表，去重并按归一化分数排序。

    向量与全文的 relevance 量纲不同（0-1 vs 无上界），不能直接按分数合并。
    RRF 仅依据排名位置计分：rrf_score(d) = Σ 1/(k + rank_r(d))，再归一化到 [0, 1]。

    Args:
        *ranked_lists: 多路已按相关度排序的结果列表，每项含 "id", "relevance", "raw"
        k: RRF 常数，默认 60

    Returns:
        去重后的结果列表，按归一化 RRF 分数降序；每项 relevance 为 [0, 1] 的归一化分数，
        retriever_from 保留该 doc 首次出现的来源。
    """
    num_channels = len(ranked_lists)
    if num_channels == 0:
        return []
    # id -> (rrf_raw_score, first_seen_item)
    score_map: Dict[Any, tuple] = {}
    for channel_idx, lst in enumerate(ranked_lists):
        for rank_one_based, item in enumerate(lst, start=1):
            doc_id = item.get("id") or id(item)
            rrf_contrib = 1.0 / (k + rank_one_based)
            if doc_id not in score_map:
                score_map[doc_id] = (0.0, dict[str, Any](item))
            raw_score, first_item = score_map[doc_id]
            score_map[doc_id] = (raw_score + rrf_contrib, first_item)
    # 归一化: normalized = rrf_score * (k+1) / num_channels，使理论最大值为 1.0
    max_possible = num_channels / (k + 1)
    merged = []
    for doc_id, (rrf_score, item) in score_map.items():
        normalized = (rrf_score / max_possible) if max_possible > 0 else 0.0
        normalized = min(1.0, max(0.0, normalized))
        item["relevance"] = normalized
        merged.append(item)
    merged.sort(key=lambda x: x.get("relevance", 0.0), reverse=True)
    return merged

def generic_search(
    query: str,
    embedding_str: str, 
    vector_store: Dict[str, Any],
    index_config: Dict[str, Any],
    log_prefix: str = "generic_knowledge_retriver"
) -> Dict[str, Any]:
    """
    根据配置执行通用检索

    Args:
        query: 检索查询文本
        vector_store: 向量库连接信息
        index_config: 单个索引的配置
        log_prefix: 日志前缀

    Returns:
        {
            "index_name": str,
            "retrieval_mode": str,
            "count": int,
            "raw_results": list  # Array[Object]，每项为 {"id", "relevance", "raw"}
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

    logger.info(f"{log_prefix}开始检索索引: {index_name}")
    logger.info(f"{log_prefix}检索模式: {retrieval_mode}, top_k: {top_k}, threshold: {threshold}")
    logger.info(f"{log_prefix}查询: {query}")

    vector_params = {**vector_store, "index": index_name, "vector_field": vector_field}

    # 多请求一些结果用于阈值过滤后仍有足够数据
    fetch_k = top_k * 2 if threshold > 0 else top_k

    # ==================== 1. 按模式执行检索，获取 TRS 原始结果 ====================
    results: List[Dict[str, Any]] = []

    if retrieval_mode == "vector":
        trs_raw = execute_select(
            base_expr=filter_emb,
            vector_params=vector_params,
            query=embedding_str,
            k=fetch_k,
            log_prefix=log_prefix,
            querytype="embedding"
        )
        results = [_parse_trs_result(item, "vector", id_field) for item in trs_raw]
        results = sorted(results, key=lambda x: x.get("relevance", 0.0), reverse=True)
        results = _dedupe_by_id(results)

    elif retrieval_mode == "fulltext":
        if filter_text:
            fulltext_query = filter_text + f' AND {text_field}:{query}'
        else:
            fulltext_query = f'{text_field}:{query}'

        trs_raw = execute_select(
            base_expr=fulltext_query,
            vector_params=vector_params,
            query=query,
            k=fetch_k,
            log_prefix=log_prefix,
            querytype="fulltext"
        )
        results = [_parse_trs_result(item, "fulltext", id_field) for item in trs_raw]
        results = sorted(results, key=lambda x: x.get("relevance", 0.0), reverse=True)
        results = _dedupe_by_id(results)

    else:
        # hybrid: 向量 + 全文各做一遍，按 id 去重合并
        vector_raw = execute_select(
            base_expr=filter_emb,
            vector_params=vector_params,
            query=embedding_str,
            k=fetch_k,
            log_prefix=log_prefix,
            querytype="embedding"
        )
        
        if filter_text:
            fulltext_query = filter_text + f' AND {text_field}:{query}'
        else:
            fulltext_query = f'{text_field}:{query}'

        fulltext_raw = execute_select(
            base_expr=fulltext_query,
            vector_params=vector_params,
            query=query,
            k=fetch_k,
            log_prefix=log_prefix,
            querytype="fulltext"
        )

        vector_parsed = [_parse_trs_result(item, "vector", id_field) for item in vector_raw]
        fulltext_parsed = [_parse_trs_result(item, "fulltext", id_field) for item in fulltext_raw]
        results = _rrf_merge(vector_parsed, fulltext_parsed)

    # ==================== 2. 阈值过滤 ====================
    if threshold > 0:
        original_count = len(results)
        results = [r for r in results if r.get("relevance", 0.0) >= threshold]
        if original_count > len(results):
            logger.info(
                f"{log_prefix}阈值过滤: 过滤掉 {original_count - len(results)} 条低于 {threshold} 的结果"
            )

    # ==================== 3. 截取 top_k ====================
    results = results[:top_k]

    logger.info(f"{log_prefix}索引 {index_name} 检索完成，返回 {len(results)} 条结果")

    # ==================== 4. 构建最终输出 ====================
    raw_results = _build_output_results(results, vector_field, remove_vector_field)

    return {
        "index_name": f"{vector_store['TRS_DATABASE_DB']}.{index_name}",
        "retrieval_mode": retrieval_mode,
        "count": len(results),
        "raw_results": raw_results
    }
