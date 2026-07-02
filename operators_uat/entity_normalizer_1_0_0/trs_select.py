# -*- coding: utf-8 -*-

import json
import numpy as np
from log import logger
from typing import Any, Dict, List

from esf_sdk_util import EsfRequests
from hybaseapi import ConnectParams, SearchParams, TRSConnection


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
        logger.error(log_prefix + f"Embedding服务调用失败: {e}")
        raise



def execute_select(
    base_expr: str,
    vector_params: dict,
    query: str,
    k: int,
    log_prefix: str = "",
    querytype: str = "embedding",
    timeout: int = 30,
) -> List[Dict[str, Any]]:
    """执行 Hybase 检索。"""

    # 解析 TRS 连接地址
    trs_url_str: str = vector_params['TRS_DATABASE_HOSTS'].strip()

    trs_db_user = vector_params["TRS_DATABASE_DB_USERNAME"]
    trs_db_pwd = vector_params["TRS_DATABASE_DB_PASSWORD"]
    trs_db_db = vector_params['TRS_DATABASE_DB']
    trs_db_table = vector_params["index"]
    # 向量查询字段
    vector_field = "feature"
    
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
                result_dict = {
                    "text": record.getString("text"),
                    "relevance": record.getRelevance(),
                    "extra": record.getString("extra"),
                }
                result_list.append(result_dict)
                i += 1
            ret_val = result_list
        else:
            logger.warning(log_prefix + "向量库 %s 检索结果为空", trs_url)
            ret_val = []

    except Exception as e:
        logger.error(log_prefix + f"连接向量库 {trs_db_db} 失败: {e}")
    finally:
        if conn:
            try:
                conn.close()
            except Exception:
                pass

    if not ret_val:
        error_msg = "所有向量库节点均不可用"
        logger.error(log_prefix + error_msg)
        raise EntityNormalizerException(error_msg)

    return ret_val
