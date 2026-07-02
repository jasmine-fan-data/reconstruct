# -*- coding: utf-8 -*-

import json
import numpy as np
import base64
from typing import List, Dict, Any, Optional

from esf_sdk_util import EsfRequests
from hybaseapi import ConnectParams, SearchParams, TRSConnection
from log import logger
from response import (
    ConfigParseException,
    EmbeddingServiceException,
    IndexConnectionException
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
        ConfigParseException: license解析失败
        IndexConnectionException: 索引连接失败
        VectorStoreException: 向量库查询失败
    """
    # 解析 TRS 连接地址
    trs_url_str: str = vector_params['TRS_DATABASE_HOSTS'].strip()

    trs_db_user = vector_params["TRS_DATABASE_DB_USERNAME"]
    trs_db_pwd = vector_params["TRS_DATABASE_DB_PASSWORD"]
    trs_db_db = vector_params['TRS_DATABASE_DB']
    trs_db_table = vector_params["index"]
    
    # 向量查询字段
    vector_field = vector_params["vector_field"]
    
    # 配置搜索参数
    param = SearchParams()
    param.setTimeOut(30)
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

    try:
        conn = TRSConnection(trs_url_str, trs_db_user, trs_db_pwd, ConnectParams())
        result_set = conn.executeSelect(f"{trs_db_db}.{trs_db_table}", query, 0, k, param)
        logger.info(log_prefix + f"成功连接向量库: {trs_db_db}")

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
            logger.warning(log_prefix + f"向量库 {trs_db_db}.{trs_db_table} 检索结果为空")
            ret_val = []

    except Exception as e:
        logger.warning(log_prefix + f"连接向量库 {trs_db_db}.{trs_db_table} 失败: {e}")
    finally:
        if conn:
            try:
                conn.close()
            except Exception:
                pass


    # if not ret_val:
    #     error_msg = "所有向量库节点均不可用"
    #     logger.error(log_prefix + error_msg)
    #     raise IndexConnectionException(error_msg)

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

    except EmbeddingServiceException:
        raise
    except Exception as e:
        logger.error(log_prefix + f"Embedding服务调用失败: {e}")
        raise EmbeddingServiceException(f"Embedding服务调用失败: {e}")
