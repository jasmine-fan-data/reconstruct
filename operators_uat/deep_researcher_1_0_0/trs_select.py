# -*- coding: utf-8 -*-

import json
import numpy as np
from typing import List, Dict, Any, Optional

from esf_sdk_util import EsfRequests
from hybaseapi import ConnectParams, SearchParams, TRSConnection, TRSRecord
from log import logger
from response import (
    EmbeddingServiceException,
    IndexConnectionException,
    RerankServiceException
)

def execute_select(base_expr: str, vector_params: dict, query: str, k: int,
                   log_prefix: str, querytype: str = 'embedding') -> List[Dict[str, Any]]:
    """
    执行向量检索

    Args:
        base_expr: 基础查询过滤条件
        vector_params: 向量库连接参数，必须包含：
            - TRS_DATABASE_HOSTS: 连接地址（分号分隔）
            - TRS_DATABASE_DB: 数据库名
            - TRS_DATABASE_LICENSE: 许可证
            - index: 表名
        query: query 或 query的embedding向量字符串
        k: 返回前k条数据
        log_prefix: 日志前缀
        querytype: 查询类型，默认为 'embedding'

    Returns:
        检索结果列表，每项包含 text、relevance、extra 字段

    Raises:
        IndexConnectionException: 索引连接失败
        VectorStoreException: 向量库查询失败
    """
    # 解析 TRS 连接地址
    trs_url_list = vector_params['TRS_DATABASE_HOSTS'].split(';')
    # 提取 host 和 port（格式: http://host:port）
    trs_db_hosts = [':'.join(url.split(':')[:-1]) for url in trs_url_list]
    trs_db_ports = [url.split(':')[-1] for url in trs_url_list]

    trs_db_user = vector_params["TRS_DATABASE_DB_USERNAME"]
    trs_db_pwd = vector_params["TRS_DATABASE_DB_PASSWORD"]
    trs_db_db = vector_params['TRS_DATABASE_DB']
    trs_db_table = vector_params["index"]

    # 向量查询字段
    vector_field = vector_params.get("vector_field", "feature")

    # 配置搜索参数
    param = SearchParams()
    param.setSortMethod("-RELEVANCE")  # 设置结果排序为相关度排序（倒排）
    param.setProperty("search.booleanfilter.query", base_expr)
    param.setProperty("search.read.strong.consistency", "false")  # 不开启强一致性
    param.setProperty("search.vector.candidates", str(100))

    logger.info(log_prefix + f"向量库查询筛选条件：{base_expr}")

    # 构造查询语句：embedding 时包装为向量字段，fulltext 时原样透传
    if querytype == "embedding":
        query = f'{vector_field}:"{query}"'
    # querytype == "fulltext" 时 query 由外部传入（如 content:"查询文本"），不包装

    # 遍历所有 TRS 节点尝试连接
    conn = None
    ret_val = []
    success = False

    error_msg = ""
    for idx, host in enumerate(trs_db_hosts):
        port = trs_db_ports[idx]
        trs_url = f"{host}:{port}"
        try:
            conn = TRSConnection(trs_url, trs_db_user, trs_db_pwd, ConnectParams())
            result_set = conn.executeSelect(f"{trs_db_db}.{trs_db_table}", query, 0, k, param)
            logger.info(log_prefix + f"成功连接向量库: {trs_url}")

            if result_set.size() > 0:
                result_list = []
                i = 0
                while i < result_set.size():
                    result_set.moveNext()
                    record = result_set.get()
                    
                    # 直接透传 TRS 原始结果，不做字段映射
                    result_list.append(record)
                    i += 1
                    
                ret_val = result_list
            else:
                logger.warning(log_prefix + f"向量库 {trs_url} 检索结果为空")
                ret_val = []

            success = True
            break  # 成功后退出循环

        except Exception as e:
            error_msg = str(e)
            logger.warning(log_prefix + f"连接向量库 {trs_url} 失败: {error_msg}")
            continue
        finally:
            if conn:
                try:
                    conn.close()
                except Exception:
                    pass

    if not success:
        logger.error(log_prefix + "trs向量库所有节点均不可用")
        raise IndexConnectionException(f"trs向量库所有节点均不可用，错误: {error_msg}")

    return ret_val


def query_embedding(query: str, emb_model_connection: dict, log_prefix: str) -> str:
    """
    将query转换为向量（embedding）

    Args:
        query: 用户查询问题
        emb_model_connection: Embedding模型服务连接参数
        log_prefix: 日志前缀

    Returns:
        向量化后的embedding字符串（逗号分隔的浮点数）

    Raises:
        EmbeddingServiceException: Embedding服务调用失败
    """
    emb_body = {
        "input": [query]
    }

    try:
        esf_requests = EsfRequests(emb_model_connection)
        result = esf_requests.post(body=json.dumps(emb_body))

        if result and 'data' in result and len(result['data']) > 0:
            result_embedding = np.array(result['data'][0]['embedding'], dtype=np.float32)
            embedding_str = ",".join([str(n) for n in result_embedding])
            logger.debug(log_prefix + f"Embedding向量维度: {len(result['data'][0]['embedding'])}")
            return embedding_str
        else:
            logger.warning(log_prefix + "Embedding服务返回结果为空")
            raise EmbeddingServiceException("Embedding服务返回结果为空")

    except Exception as e:
        logger.error(log_prefix + f"Embedding服务调用失败: {str(e)}")
        raise EmbeddingServiceException(f"Embedding服务调用失败: {str(e)}")


def parse_trs_raw_result(
    raw_item: TRSRecord,
    retrieve_from: str, 
    id_field: str,
    text_field: str
) -> Dict[str, Any]:
    """解析 TRS 返回的单条原始结果，组装为结构化格式"""
    raw_dict = {}

    column_map = raw_item.getColumnMap()
    if column_map:
        for col_name in column_map:
            try:
                value = raw_item.getString(col_name)
                raw_dict[col_name] = value
            except Exception as e:
                logger.warning(f"提取字符按 {col_name} 失败: {e}")
                raw_dict[col_name] = None

    return {
        "content_no": raw_item.getString(id_field),
        "content": raw_item.getString(text_field),
        "score": raw_item.getRelevance(),
        "retrieve_from": retrieve_from,
        "metadata": raw_dict
    }


def dedup_by_id(results: List[Dict[str, Any]], id_field: str) -> List[Dict[str, Any]]:
    """
    按 id 字段去重，保留首次出现的记录（通常 relevance 更高的排在前面）

    Args:
        results: 检索结果列表，每项包含 id、relevance 字段

    Returns:
        去重后的结果列表
    """
    seen = set()
    deduped = []
    for item in results:
        key = item.get(id_field) or id(item)
        if key not in seen:
            seen.add(key)
            deduped.append(item)
    return deduped


def bge_rerank(query, rrk_model_connection: dict, rerank_num: int, docs_list: List[Dict[str, Any]], log_prefix: str) -> List[Dict[str, Any]]:
    """
    使用 BGE Rerank 模型对检索结果进行重排序

    Args:
        query: 用户查询问题
        rrk_model_connection: Rerank模型服务连接参数
        rerank_num: 重排序后保留的文档数量
        results: 检索结果列表，每项包含 text、relevance 字段
        log_prefix: 日志前缀
    """
    rerank_body = {
        "model": rrk_model_connection["ApiName"],
        "query": query,
        "documents": docs_list
    }

    try:
        esf_requests = EsfRequests(rrk_model_connection)
        result = esf_requests.post(body=json.dumps(rerank_body))

        return result

    except Exception as e:
        logger.error(log_prefix + f"BGE Rerank 模型调用失败: {str(e)}")
        raise RerankServiceException(f"BGE Rerank 模型调用失败: {str(e)}")

        