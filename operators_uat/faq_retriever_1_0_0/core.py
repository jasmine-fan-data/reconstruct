# -*- coding: utf-8 -*-

import numpy as np
import requests
from typing import List, Dict, Any
from log import logger
from rag_tool import rag_embedding_qa_threshold, rag_embedding_qa_raw_trs

def match_faq(
    intent_label: str,
    rewritten_query: str,
    expanded_queries: List[str],
    messages: List[Dict[str, str]],
    vector_params: Dict[str, Any],
    embedding_service: Dict[str, Any],
    confidence_threshold:float,
    index_config:List[Dict[str, Any]],
    top_k: int
) -> List[Dict[str, Any]]:
    """
    使用 embedding_service 对本地模拟 FAQ 做语义匹配，返回 candidates 列表。

    返回的每个 candidate 结构：
    {
      "doc_id": "...",
      "source_file": "...",
      "content": "问题：xxx，答案：xxx",
      "corpus": "",
      "score": 0.92
    }
    """
    logger.info("开始进行 FAQ 模拟检索（本地数据 + embedding）...")

    # 获取有效 query 文本
    
    res = []
    #faq_query = 'Q：' + vector_params["query"]
    faq_query = vector_params["query"]
    emb_filter_expr = ""
    log_prefix="【FAQ检索】"
    #user_id="kf"
    #knowledge_type="全部", 
    #knowledge_column="数智普惠"

    res_faq_info = {}
    res_faq_info["faq_id"] = ""
    res_faq_info["faq_answer"] = ""
    res_faq_info["hit"] = False
    wd_type = intent_label
    res_faq_info["wd_type"] = wd_type
    query_result_qa_raw = rag_embedding_qa_raw_trs(faq_query, vector_params,embedding_service,emb_filter_expr, top_k,wd_type, log_prefix )
    
    
    #if res_faq_info["wd_type"] == 'knowledge':
    query_result_qa = rag_embedding_qa_threshold(query_result_qa_raw, confidence_threshold, log_prefix)
        #[ret.update({}) for ret in query_result_qa]
    if query_result_qa:
        for i,value in enumerate(query_result_qa):
            if i == 0:
                faq_id = value.get("content_no", "")
                faq_answer = extract_answer_from_content(value.get("metadata", "")["corpus"])
                faq_answer = value.get("metadata", "")["corpus"]
                res_faq_info["faq_id"] = faq_id
                res_faq_info["faq_answer"] = faq_answer
                
            # print("FAQ检索结果："+value)
            res_dict = {"retriever_from":"faq_res",
                        "score":value["score"],
                        "content_no": value['content_no'],
                        "content": value['content'],
                        "metadata": value['metadata']}
            res.append(res_dict)
        #res_new = {"doc_reference_json": res}
        # 排序取 top_k
        num_k = min(top_k,len(res))
        res = sorted(res, key=lambda x: x["score"], reverse=True)[:num_k]   
        res_faq_info["hit"] = True    

    else:
        faq_answer = ''    
        res = []
        res_faq_info["faq_id"] = ''
        res_faq_info["faq_answer"] = faq_answer
        res_faq_info["hit"] = False 


        
            
        #res_key_list = list(res_dict.keys())
        #res = res_key_list[0]


    return res,res_faq_info


def extract_answer_from_content(content: str) -> str:
    """
    从 content 字段中解析出答案部分。
    content 格式类似： "问题：xxx 答案：yyy"
    """
    marker = "答案："
    idx = content.find(marker)
    if idx == -1:
        return content
    return content[idx + len(marker):].strip()
