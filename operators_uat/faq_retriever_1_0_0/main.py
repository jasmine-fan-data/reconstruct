# -*- coding: utf-8 -*-
from rag_tool import rag_embedding_qa_threshold, rag_embedding_qa_raw_trs
import os
import sys
#root_path = os.getcwd()
#sys.path.append(root_path)
from loguru import logger
import json
from typing import Dict, Any, List
from params import *
from log import logger
from response import ResMsg, ResponseCode, ResponseMessage
from core import match_faq,extract_answer_from_content
import copy    
from utils import build_effective_query,add_error,get_errors_str


def run(inputs: Dict[str, Any]):
    """
    faq_retriever 算子入口。

    文档规范输入字段：
    - intent_label: string
    - rewritten_query: string (optional)
    - expanded_queries: array (optional)
    - messages: array (required)
    - vector_store: json (required, 这里保留但不使用，模拟场景可忽略)
    - index_config: json (required，包含 index_name / top_k)
    - confidence_threshold: float (optional, default 0.9)
    - embedding_service: json (required)
    """
    resp = ResMsg()

    try:
        messages: List[Dict[str, Any]] = inputs.get("messages") or []
        rewritten_query: str = inputs.get("rewritten_query", "")
        expanded_queries: List[str] = inputs.get("expanded_queries") or []
        vector_store: Dict[str, Any] = inputs.get("vector_store") or {}  
        index_config: List[Dict[str, Any]] = inputs.get("index_config") or []
        embedding_service: Dict[str, Any] = inputs.get("embedding_service") or {}
        confidence_threshold: float = inputs.get("confidence_threshold", 0.9)
        intent_label: str = inputs.get("intent_label", "knowledge_base")
        # 参数校验（按文档要求 messages / index_config / embedding_service 必须有）
        if not messages or not index_config or not embedding_service or not vector_store:
            logger.error("faq_retriever 参数校验失败：messages/index_config/embedding_service/vector_store 不能为空")
            resp.update(
                code=ResponseCode.PARAM_FAIL,
                msg=ResponseMessage.PARAM_FAIL,
                data={}
            )
            return resp.data
        embedding_service_new = copy.deepcopy(embedding_service)
        #embedding_service_new["ModelSDKUrl"] = "http://21.64.210.175/api/esf/gateway"
        embedding_service_new["ModelType"] = "embedding_service"
        embedding_service_new["BranchId"] = "9901"    
        query = build_effective_query(rewritten_query, expanded_queries, messages)    
        vector_params = copy.deepcopy(vector_store)
        vector_params["index"] = index_config[0]["index_name"] 
        vector_params["top_k"] = index_config[0]["top_k"] 
        vector_params["threshold"] = confidence_threshold #0.5
        vector_params["query"] = query
        # 这里不真正使用 vector_store / index_name，只做模拟，所以取一个最大 top_k 即可
        top_k = vector_params["top_k"]
        # 命中判断
        hit = False
        faq_id = ""
        faq_answer = ""
        # 返回相似度最高的n条
        candidates,res_faq_info = match_faq(
            intent_label=intent_label,
            rewritten_query=rewritten_query,
            expanded_queries=expanded_queries,
            messages=messages,
            vector_params=vector_params,
            embedding_service=embedding_service_new,
            confidence_threshold=confidence_threshold,
            index_config=index_config,
            top_k=top_k,
        )
        if '答：' in res_faq_info["faq_answer"]:
            res_faq_info["faq_answer"] = res_faq_info["faq_answer"].split('答：')[1]
        resp.update(
            code=ResponseCode.SUCCESS,
            msg=ResponseMessage.SUCCESS,
            data={
                "hit": res_faq_info["hit"],
                "faq_id": res_faq_info["faq_id"],
                "faq_answer": res_faq_info["faq_answer"],
                "candidates": candidates
            }
        )
        return resp.data

    except Exception as e:
        logger.exception("faq_retriever run() 内发生业务异常")
        add_error(e)
        errors_str = get_errors_str()
        resp.update(
            code=ResponseCode.BUSINESS_FAIL,
            msg=f"业务处理失败: {errors_str}" if errors_str else f"业务处理失败: {str(e)}",
            data={"candidate_docs": []}
        )
        return resp.data


if __name__ == "__main__":
    demo_input = {
        "messages": [
            {
                "role": "user",
                #"content": "基金定投业务签约渠道是什么"
                "content": "为什么指标助手部分或全部数据缺失？"
            }
        ],
        #"rewritten_query": "基金定投业务签约渠道是什么",
        "rewritten_query": "为什么指标助手部分或全部数据缺失？",
        "expanded_queries": [
        ],
        
        "vector_store": { 
            "TRS_DATABASE_HOSTS": "http://21.64.192.161:5555;http://21.64.192.114:5555;http://21.64.192.80:5555;http://21.64.192.60:5555;http://21.64.192.27:5555;http://21.64.192.52:5555",
            "TRS_DATABASE_DB": "idx",
            #"TRS_DATABASE_DB": "kep",
            "TRS_DATABASE_LICENSE": "Tq43M5w5iW+QmcQzrO6XydI5c2zuJ7PRLRCHtKK5LBcmFGBG3fey9H7VRHnYkTEjF08x1omcHtweQNhLnL8P7qVk3ZBK3HZsy4YzL8OCm0NVoYXlO/N57mbOtK7/Jlsh"
            },
        "embedding_service": {
            "ModelType":"embedding_service",
            "ModelSDKUrl": "http://21.64.210.175/api/esf/gateway",
            "SourceSysId": "05600004",
            "ConsumerId": "10890001",
            "ServiceAdr":"http://esb.spdbbiz.com:7603/services/S120021484",
            "ServiceAction":"urn:/AIIfcCptyGtwStmSvc",
            "BranchId":"9901",
            "ApiName":"bge-m3-fengxian-new"
        },
        "index_config": [
            #{"index_name": "merge_gp_202506185","top_k": 5 }
            {"index_name": "llm_3a40ff357a024b7e9896e1a5c51cafbd","top_k": 3 }
        ],
        "confidence_threshold": 0,
        "intent_label":"index_base"
        #"intent_label":"knowledge_base"
    }

    result = run(demo_input)
    print(json.dumps(result, ensure_ascii=False, indent=2))
print(11)