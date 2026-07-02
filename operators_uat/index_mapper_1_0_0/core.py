# -*- coding: utf-8 -*-

from __future__ import annotations

import hashlib
from typing import Any
import json
from log import logger
from esf_sdk_util import EsfRequests
from trs_select import execute_select, query_embedding
from response import (
    VectorSearchException, 
    EmbeddingException, 
    RerankException,
    IndexMapperException
)
from error_tracker import add_error


# ---------------------------------------------------------------------------
# Constants
# ---------------------------------------------------------------------------

_SCENE_MAPPING: dict[str, str] = {
    "cwfx_index": "上市公司标准值口径",
    "cwfxkq_index": "行内客户标准值口径",
    "tj_ty_index": "同业指标口径",
    "ncma_index": "内部经营指标口径",
    "jg_index": "监管指标口径",
}


def _hybase_retrieve(emp_id: str, emb_model_connection: dict, vector_param: dict, 
                    query: str, filter_expr: str, retrieve_num: int, 
                    log_prefix: str) -> List[Dict[str, Any]]:
    """
    通过向量库进行指标检索
    
    Args:
        emp_id: 员工ID
        emb_model_connection: Embedding模型连接参数
        vector_param: 向量库连接参数
        query: 查询文本
        filter_expr: 过滤表达式
        retrieve_num: 召回数量
        log_prefix: 日志前缀
    
    Returns:
        检索结果列表
        
    Raises:
        EmbeddingException: Embedding服务调用失败
        VectorSearchException: 向量检索失败
    """
    # 获取查询文本的向量表示
    embedding_str = query_embedding(query, emb_model_connection, log_prefix)
    
    if not embedding_str:
        logger.warning(log_prefix + "向量化结果为空")
        return []
    
    # 执行向量库检索
    ret_val = execute_select(filter_expr, vector_param, embedding_str, retrieve_num, log_prefix, 'embedding')
    logger.info(log_prefix + f"向量库检索完成，召回 {len(ret_val) if ret_val else 0} 条结果")
    
    return ret_val if ret_val else []

def _bge_rerank_esf_api(emp_id: str, query: str, rrk_model_connection: dict, 
                       docs_list: List[str], log_prefix: str) -> Dict[str, Any]:
    """
    调用Rerank服务对候选文档进行精排
    
    Args:
        emp_id: 员工ID
        query: 查询文本
        rrk_model_connection: Rerank模型连接参数
        docs_list: 候选文档列表
        log_prefix: 日志前缀
    
    Returns:
        Rerank服务返回结果
        
    Raises:
        RerankException: Rerank服务调用失败
    """
    rrk_body = {
        "model": rrk_model_connection["ApiName"],
        "query": query,
        "documents": docs_list
    }

    try:
        esf_requests = EsfRequests(rrk_model_connection)
        result = esf_requests.post(body=json.dumps(rrk_body))
        
        if not result:
            raise RerankException("Rerank服务返回结果为空")

        return result
        
    except RerankException:
        raise
    except Exception as e:
        logger.error(log_prefix + f"Rerank服务调用失败: {e}")
        raise RerankException(f"Rerank服务调用失败: {e}")

# ---------------------------------------------------------------------------
# Core mapping logic
# ---------------------------------------------------------------------------

def get_scene_name(scene_id: str) -> str:
    """获取场景中文名称。"""
    return _SCENE_MAPPING.get(scene_id, scene_id)


def map_kpi_to_index(
    kpi_name: str,
    emp_id: str,
    vector_store: dict[str, Any],
    embedding_params: dict[str, Any],
    rerank_params: dict[str, Any],
    index_config: list[dict[str, Any]],
    rerank_num: int = 5,
    retrieval_score: float = 0.7,
) -> list[dict[str, Any]]:
    """
    将指标名称映射到标准指标 ID（Mock 实现）。

    返回映射结果列表（最多 rerank_num 条）。
    """
    try:
        logger.info(f"开始映射指标: {kpi_name}, 索引配置数量: {len(index_config)}")

        # 1. 多索引向量召回
        all_results: list[dict[str, Any]] = []
        # 构建过滤条件：只检索 INDEX 类型的知识
        filter_expr = 'extra:"knowledge_type\\": \\"INDEX"'
        for cfg in index_config:
            index_name = cfg.get("index_name", "")
            top_k = cfg.get("top_k", 5)
            vector_params = {
                **vector_store,
                "index": index_name,
                "top_k": top_k,
            }
            all_results.extend(_hybase_retrieve(emp_id, embedding_params, vector_params, kpi_name, 
                                filter_expr, top_k, ""))

        if not all_results:
            logger.warning(f"指标 '{kpi_name}' 召回结果为空")
            return []

        logger.info(f"从 {len(index_config)} 个索引召回共 {len(all_results)} 条结果")

        # 2. 过滤低于阈值的结果，提取指标名称用于Rerank
        filtered_names = list(set([
            d['knowledge_content'] for d in all_results 
            if d.get('relevance', 0) >= retrieval_score
        ]))

        if not filtered_names:
            logger.warning(f"指标 '{kpi_name}' 召回结果全部低于阈值 {retrieval_score}")
            return []

        # 3. Rerank 精排
        rerank_result = _bge_rerank_esf_api(emp_id, kpi_name, rerank_params, filtered_names, "")
        # 提取Rerank后的排名结果
        ranking = rerank_result.get('output', {}).get('rankings', [])[:rerank_num]
        reranked_names = [item['document'] for item in ranking]

        # 根据Rerank结果过滤原始检索结果
        reranked = [d for d in all_results if d.get('knowledge_content') in reranked_names]

        # 4. 构建映射结果
        mapped: list[dict[str, Any]] = []
        seen_keys = set()  # 用于 (kpi_id, scene) 去重

        for r in reranked:
            metadata = r.get("metadata", {})
            try:
                meta = json.loads(metadata)
            except json.JSONDecodeError as e:
                logger.warning(f"metadata解析失败: {e}, 原始值: {metadata[:100]}...")
                return []
            kpi_id = meta.get("knowledge_id", "")
            scene = meta.get("label_1_id", "")

            # 按 (kpi_id, scene) 去重
            dedup_key = (kpi_id, scene)
            if dedup_key in seen_keys:
                continue
            seen_keys.add(dedup_key)

            mapped.append({
                    "kpi_name": r.get("knowledge_content", ""),
                    "kpi_id": kpi_id,
                    "scene": scene,
                    "scene_name": get_scene_name(scene),
                    "score": r.get("relevance", 0),
                    "metadata": meta,
                })
        logger.info(f"指标 '{kpi_name}' 映射完成，返回 {len(mapped)} 条结果")
        return mapped
    except EmbeddingException as e:
        add_error(e)
        logger.error(f"指标 '{kpi_name}' 向量化失败: {e.message}")
    except VectorSearchException as e:
        add_error(e)
        logger.error(f"指标 '{kpi_name}' 检索失败: {e.message}")
    except IndexMapperException as e:
        add_error(e)
        logger.error(f"指标 '{kpi_name}' 映射失败: {e.message}")
    except Exception as e:
        add_error(e)
        logger.error(f"指标 '{kpi_name}' 检索异常: {e}")
