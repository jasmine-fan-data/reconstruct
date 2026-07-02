# -*- coding: utf-8 -*-

import re
from typing import List, Dict, Any, Optional, Set
from log import logger
import requests
import jieba
import json


from utils import request_llm_with_retry, extract_json,batch_split_list,FilterServiceError   #
from prompt_regex import *  #
from error_tracker import add_error

# 大模型相关性过滤
def llm_relevance_filter(query: str, candidate_docs: List[Dict[str, Any]], llm_service:Dict[str, Any],batch_size=5,threshold=2):
    """
    批量检查 5 段文本内容是否安全合规。
    返回结构化结果，顺序与输入一致。
    """
    batchs = batch_split_list(candidate_docs, batch_size)
    result = []
    model_name = llm_service["model_name"]
    llm_url = llm_service["base_url"] 
    llm_token = llm_service["api_key"] 
    for batch in batchs:
        used_batch_info = [{
                "index": i,
                "query": query,
                "corpus":doc.get("metadata", {}).get("corpus", "")
            } for i,doc in enumerate(batch)]
        user_prompt = f"请审核以下 {len(used_batch_info)} 段文本，并按指定 JSON 输出：\n\n{str(used_batch_info)}"
        res_json = request_llm_with_retry(
            llm_params={
                "model": model_name,   # ← 替换成你自己的模型名称
                "url": llm_url,
                "token": llm_token,
            },
            system_prompt='/no_think'+relevance_filter_sys_prompt.replace("{{batch_size-1}}", str(len(used_batch_info)-1)),
            user_prompt='/no_think'+user_prompt,
            retry_times=2
        )

        res_content = res_json.get("choices", [])[0].get("message", {}).get("content", "")
        res_useful = extract_json(res_content)
        # print(len(res_useful))
        # print(len(batch))
        check_list = list(zip(batch, res_useful))
        # print(check_list)
        for doc, check in check_list:
            is_safe = check.get("score"," 0") >= threshold
            if is_safe:
                result.append(doc)
            else:
                corpus = doc.get("metadata", {}).get("corpus", "")
                logger.info(f"问题：{query}LLM相关性过滤移除备选切片:\n\t {corpus}, \n\t原因: {check.get('reasons', [])}")
    return result



# 正则安全过滤
def regex_compliance_filter(candidate_docs: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """
    合规过滤：移除包含敏感内容、诈骗词、违规意图的文档。
    可根据实际需要扩展。
    """
    pattern = re.compile("|".join(map(re.escape, sensitive_keywords)), re.IGNORECASE)
    filtered = []
    for doc in candidate_docs:
        corpus = doc.get("metadata", {}).get("corpus", "")
        if pattern.search(corpus):
            logger.info(f"合规过滤移除备选文档: \n\t文档id：{doc.get('doc_id', 'unknown')}，\n\t备选文档内容：{corpus}")
        else:
            filtered.append(doc)
    return filtered


# 入口函数
def apply_filters(candidate_docs: List[Dict[str, Any]], llm_service:Dict[str, Any],filter_types: List[str], query: str) -> List[Dict[str, Any]]:
    """
    按 filter_types 顺序执行多重过滤。
    """
    use_llm = True

    filtered_docs = candidate_docs

    # 正则安全过滤
    logger.info(f"初始候选文档数量: {len(filtered_docs)}")


    if "compliance" in filter_types:
        try:
            logger.info(f"开始正则合规过滤，剩余备选文档数量: {len(filtered_docs)}")
            filtered_docs = regex_compliance_filter(filtered_docs)
        except Exception as e:
            add_error(e)
            logger.exception(f"正则合规过滤失败: {e}")
            raise FilterServiceError("正则合规过滤失败") from e
        # print(len(filtered_docs))
    if not filtered_docs:
        return []
    

    # 大模型相关性过滤
    if "relevance" in filter_types and use_llm:
        try:
            logger.info(f"开始llm相关度过滤，剩余备选文档数量: {len(filtered_docs)}")
            filtered_docs = llm_relevance_filter(
                query=query,
                candidate_docs=filtered_docs,
                llm_service=llm_service,
                batch_size=5
            )
        except Exception as e:
            add_error(e)
            logger.exception(f"大模型安全过滤失败: {e}")
        # print(len(filtered_docs))


    if not filtered_docs:
        return []

    return filtered_docs

