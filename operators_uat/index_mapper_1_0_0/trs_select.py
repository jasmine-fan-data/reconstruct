# -*- coding: utf-8 -*-

import json
import numpy as np
from typing import List, Dict, Any, Optional

from esf_sdk_util import EsfRequests
from hybaseapi import ConnectParams, SearchParams, TRSConnection
from error_tracker import add_error
from log import logger
from response import VectorSearchException, EmbeddingException, ConfigParseException


def execute_select(base_expr: str, vector_params: dict, query: str, k: int, 
                   log_prefix: str, querytype: str = 'embedding') -> List[Dict[str, Any]]:
    """
    执行向量检索
    
    Args:
        base_expr: 基础查询过滤条件
        vector_params: 向量库连接参数
        query: query 或 query的embedding向量字符串
        k: 返回前k条数据
        log_prefix: 日志前缀
        querytype: 查询类型，默认为 'embedding'
    
    Returns:
        检索结果列表，每项包含 knowledge_content、relevance、metadata 字段
        
    Raises:
        ConfigParseException: license解析失败
        VectorSearchException: 向量检索失败
    """
    # 解析 TRS 连接地址
    trs_url_list = vector_params['TRS_DATABASE_HOSTS'].split(';')
    # 提取 host 和 port（格式: http://host:port）
    trs_db_hosts = [':'.join(url.split(':')[:-1]) for url in trs_url_list]
    trs_db_ports = [url.split(':')[-1] for url in trs_url_list]

    trs_db_user = vector_params['TRS_DATABASE_DB_USERNAME']
    trs_db_pwd = vector_params['TRS_DATABASE_DB_PASSWORD']
    trs_db_db = vector_params['TRS_DATABASE_DB']
    trs_db_table = vector_params["index"]

    # 配置搜索参数
    param = SearchParams()
    param.setSortMethod("-RELEVANCE")  # 设置结果排序方式为相关度排序 -倒排
    param.setProperty("search.booleanfilter.query", base_expr)
    param.setProperty("search.read.strong.consistency", "false")  # 设置不开启强一致性
    param.setProperty("search.vector.candidates", str(100))  # 设置候选节点数(按需，可以不设,默认为recordNum的值)

    logger.info(log_prefix + f"向量库查询筛选条件：{base_expr}")
    
    # 构造向量查询语句
    if querytype=='embedding':
        query = "feature:\"" + query + "\""

    # 遍历所有 TRS 节点尝试连接
    conn = None
    ret_val = []
    success = False
    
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
                    result_dict = {
                        'knowledge_content': record.getString("text"),
                        'relevance': record.getRelevance(),
                        'metadata': record.getString('extra')
                    }
                    result_list.append(result_dict)
                    i += 1
                ret_val = result_list
            else:
                logger.warning(log_prefix + f"向量库 {trs_url} 检索结果为空")
                ret_val = []

            success = True
            break  # 成功后退出循环
            
        except Exception as e:
            err = str(e)
            logger.warning(log_prefix + f"连接向量库 {trs_url} 失败: {e}")
        finally:
            if conn:
                try:
                    conn.close()
                except Exception:
                    pass
    
    if not success:
        error_msg = f"所有向量库节点均不可用: {err}"
        logger.error(log_prefix + error_msg)
        raise VectorSearchException(error_msg)
    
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
        EmbeddingException: Embedding服务调用失败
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
            return embedding_str
        else:
            logger.warning(log_prefix + "Embedding服务返回结果为空")
            return ""
            
    except Exception as e:
        logger.error(log_prefix + f"Embedding服务调用失败: {e}")
        raise EmbeddingException(f"Embedding服务调用失败: {e}")
