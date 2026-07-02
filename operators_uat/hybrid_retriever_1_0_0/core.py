# -*- coding: utf-8 -*-
import random
from log import logger
import requests
from typing import List, Dict, Any
from rag_tool import rag_embedding_d_trs, rag_text_d_trs


def hybrid_search(query, vector_params,top_k,expanded_queries, embedding_service, index_config,log_prefix):
    """
    模拟向量检索 + BM25 检索融合
    """
    logger.info("开始模拟混合检索...")
    #candidates = []
    res = {}
    
    emb_filter_expr = ""
    
    #user_id="kf"
    #knowledge_type="全部", 
    #knowledge_column="数智普惠"
    query_result_emb = rag_embedding_d_trs(query, vector_params,embedding_service,emb_filter_expr, top_k, log_prefix+"_向量" )
    [ret.update({"retriever_from":"emb_res"}) for ret in query_result_emb]
    
    query_result_text = rag_text_d_trs(query, vector_params,emb_filter_expr, top_k, log_prefix+"_文本" )
    [ret.update({"retriever_from":"text_res"}) for ret in query_result_text]
    #res["emb_res"]=query_result_emb
    #res["text_res"]=query_result_text
    if isinstance(query_result_text,list):
        return query_result_emb+query_result_text
    else:
        return query_result_emb    



