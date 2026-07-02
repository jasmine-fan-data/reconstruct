# -*- coding: utf-8 -*-

import requests
import json 

from typing import List, Dict, Any
from log import logger
from xml.sax.saxutils import escape
from esf_sdk_util import *
from params import *
from response import ESFServiceException, RerankServiceException

def bge_rerank_esf_api(query, rrk_model_connection, docs_list, log_prefix):
    '''调用rerank api'''

    rrk_body = {
        "model": rrk_model_connection["ApiName"],
        "query": query,
        "documents": docs_list
    }

    esf_requests = EsfRequests(rrk_model_connection)
    result = esf_requests.post(body=json.dumps(rrk_body))

    return result    


        
def bge_rerank_esf(query, rrk_model_connection, candidate_docs, k, rerank_TH, log_prefix, reference_len=8000):
    # 合并向量与全文召回结果
    logger.info(f"{log_prefix}输入rerank模型知识数量：{len(candidate_docs)}")

    if not candidate_docs:
        return []

    try:
        # 优化：预处理文档内容，避免重复处理
        docs_list = [escape(ret.get('content', '')) for ret in candidate_docs]
        
        # 调用rerank esf接口
        result = bge_rerank_esf_api(query, rrk_model_connection, docs_list, log_prefix)
        
        # 解析 rerank 结果，更新相关性分数
        rankings = result.get("output", {}).get("rankings", [])
        
        # 优化：使用字典映射更新分数，避免多次遍历
        score_map = {ranking.get("index", -1): ranking.get("relevance_score", 0) 
                    for ranking in rankings}
        for idx, doc in enumerate(candidate_docs):
            if idx in score_map:
                doc["score"] = score_map[idx]
        
        # 按rerank_TH阈值过滤并排序
        filtered_ret = [doc for doc in candidate_docs if doc.get("score", 0) >= rerank_TH]
        reranked_ret = sorted(filtered_ret, key=lambda x: x.get("score", 0), reverse=True)

    except ESFServiceException as e:
        logger.error(f"{log_prefix} ESF服务异常: {str(e)}")
        raise e
    except Exception as e:
        logger.error(f"{log_prefix} Rerank服务异常: {str(e)}")
        raise RerankServiceException(f"重排序错误: {str(e)}")

    logger.info(f"{log_prefix}筛选后的精排content结果数：{len(reranked_ret)}")

    # 按照corpus去重，取top_k
    res = get_corpus(reranked_ret, reference_len, k)
    logger.info(f"{log_prefix}实际参考corpus知识条目数：{len(res)}")

    return res

# def bge_rerank_esf(query, rrk_model_connection, candidate_docs, k, rerank_TH, log_prefix, reference_len=8000):
#     # 合并向量与全文召回结果
#     logger.info(log_prefix + "输入rerank模型知识数量：" + str(len(candidate_docs)))

#     if not candidate_docs:
#         return []

#     all_ret = candidate_docs.copy()
#     try:
#         docs_list = [escape(ret.get('content', '')) for ret in all_ret]
        
#         # 调用rerank esf接口
#         result = bge_rerank_esf_api(query, rrk_model_connection, docs_list, log_prefix)
        
#         # 解析 rerank 结果，更新相关性分数
#         rankings = result.get("output", {}).get("rankings", [])

#         for ranking in rankings:
#             idx = ranking.get("index", -1)
#             score = ranking.get("relevance_score", 0)
#             if 0 <= idx < len(all_ret):
#                 all_ret[idx]["score"] = score
        
#         # 按rerank_TH阈值过滤
#         filtered_ret = [ret for ret in all_ret if ret.get("score", 0) >= rerank_TH]
        
#         # 按rerank分数重新排序
#         reranked_ret = sorted(filtered_ret, key=lambda x: x.get("score", 0), reverse=True)

#     except ESFServiceException as e:
#         logger.error(f"{log_prefix} ESF服务异常: {str(e)}")
#         raise e
#     except Exception as e:
#         logger.error(f"{log_prefix} Rerank服务异常: {str(e)}")
#         raise RerankServiceException(f"重排序错误: {str(e)}")

#     logger.info(log_prefix + '筛选后的精排content结果数：' + str(len(reranked_ret)))

#     # 按照corpus去重，取top_k
#     res = get_corpus(reranked_ret, reference_len, k)
#     logger.info(log_prefix + '实际参考corpus知识条目：' + f'{res}')
#     logger.info(log_prefix + '实际参考corpus知识条目数：' + str(len(res)))

#     return res

# def get_corpus_old(result_rerank, lenPrompt, topK=100):
#     """召回结果按照corpus去重，并设置corpus最长限制"""

#     final_reference, corpus_all, cur_len = [], [], 0

#     for result in result_rerank:
#         metadata = result.get("metadata", {})
#         corpus = metadata.get("corpus", "")

#         if corpus not in corpus_all:
#             corpus_all.append(corpus)
#             cur_len += len(corpus)
            
#             if cur_len > lenPrompt or len(final_reference) >= topK:
#                 break

#             final_reference.append(result)

#     return final_reference
# 优化后：使用集合查找，时间复杂度O(n)
def get_corpus(result_rerank, lenPrompt, topK=100):

    """召回结果按照corpus去重，并设置corpus最长限制"""

    final_reference, corpus_set, cur_len = [], set(), 0
    for result in result_rerank:
        metadata = result.get("metadata", {})
        corpus = metadata.get("corpus", "")
        if corpus not in corpus_set:
            corpus_set.add(corpus)
            cur_len += len(corpus)
            if cur_len > lenPrompt or len(final_reference) >= topK:
                break
            final_reference.append(result)
    return final_reference



