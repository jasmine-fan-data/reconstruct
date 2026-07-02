# -*- coding: utf-8 -*-

import requests
import json
from typing import List, Dict, Any
#from mock_api import my_stream
from params import *
import time
import re
from log import logger
from utils import *



def answer_prompt(candidate_docs_o,query,his_messages_text,starttime,llm_service,log_prefix):
    weekdays = ["星期一", "星期二", "星期三", "星期四", "星期五", "星期六", "星期日"]
    t = time.localtime()
    today = time.strftime("%Y-%m-%d ", t) + weekdays[t.tm_wday]    
    try:
        candidate_docs = filter_candidate_docs(candidate_docs_o)
        ## 当符合格式的精排结果大于0条
        if len(candidate_docs) > 0:
            retriever_from_set = set([item["retriever_from"] for item in candidate_docs ])
            if 'faq_res' in retriever_from_set:
                system_prompt = qa_system_prompt   
                user_prompt = qa_user_prompt 
            else:
                system_prompt = d_system_prompt   
                user_prompt = d_user_prompt 
            # 拼接提示词
            d_system_prompt_input = system_prompt.format(today=today)
            reference_str = ""
            for i, context_item in enumerate(candidate_docs):
                temp_content = context_item['metadata']['corpus']
                reference_str = "{}\n【知识{}】\n{}".format(reference_str, i + 1, temp_content)
            d_user_prompt_input = user_prompt.format(his_message=his_messages_text,
                                                       query=query,
                                                       reference=reference_str)

            # 大模型根据检索后知识进行回答
            final_result = my_stream('/no_think'+d_system_prompt_input, '/no_think'+d_user_prompt_input, candidate_docs,
                                     break_down_answer, '', starttime, llm_service, log_prefix )

            # 有召回拿召回数据--202411225 add
            #final_rec_questions = process_rec_questions(new_query_result_qa_raw, final_result[0])
            #logger.info(log_prefix + "推荐问题实际逻辑处理后返回（原始数据可见faq向量库召回）：" + f'{final_rec_questions}')
            res_content = remove_think_tags(final_result[1])
            res_referlist = final_result[0]

            # 统一构造 reference 对象列表
            reference_list = [
                {
            "doc_id": d.get("metadata",{}).get("doc_id",""),
            "chunk_id": d.get("content_no"),
            "index_name": "trs_table",
            "source_file": d.get("metadata",{}).get("department","")
                }
                for d in res_referlist
             ]
        else:
            # 拼接提示词
            d_system_prompt_input = free_chat_system_prompt.format(today=today)
            reference_str = ""
            d_user_prompt_input = free_chat_user_prompt.format(his_message=his_messages_text,
                                                       query=query,
                                                       reference=reference_str)

            # 大模型根据检索后知识进行回答
            final_result = my_stream('/no_think'+d_system_prompt_input, '/no_think'+d_user_prompt_input, candidate_docs,
                                     break_down_answer, '', starttime, llm_service, log_prefix )

            # 有召回拿召回数据--202411225 add
            #final_rec_questions = process_rec_questions(new_query_result_qa_raw, final_result[0])
            #logger.info(log_prefix + "推荐问题实际逻辑处理后返回（原始数据可见faq向量库召回）：" + f'{final_rec_questions}')
            res_content = remove_think_tags(final_result[1])
            res_referlist = final_result[0]

            # 统一构造 reference 对象列表
            reference_list = [
                {
            "doc_id": '',
            "chunk_id": '',
            "index_name": '',
            "source_file": ''
                }
                
             ]
        return res_content,reference_list,candidate_docs
        
    except Exception as e:
        logger.error(log_prefix + f'{e}')
        logger.error(log_prefix + '大模型生成答案失败')
        add_error(e)

        return query,[]


def filter_candidate_docs(candidate_doc_list):
    """
    过滤candidate_doc列表，只保留符合格式要求的元素。
    格式要求：元素中包含'retriever_from'，'metadata'，'metadata.corpus'。
    """
    filtered_list = []
    for doc in candidate_doc_list:
        # 检查元素是否是字典
        if not isinstance(doc, dict):
            continue
        # 检查'retriever_from'和'metadata'键是否存在
        if 'retriever_from' not in doc or 'metadata' not in doc:
            continue
        # 检查'metadata'的值是否是字典
        if not isinstance(doc['metadata'], dict):
            continue
        # 检查'metadata'中是否有'corpus'键
        if 'corpus' not in doc['metadata']:
            continue
        # 所有条件满足，保留
        filtered_list.append(doc)
    return filtered_list


def _build_sse_chunk(base_obj: dict, reference: list) -> str:
    """
    在原始 SSE JSON 上注入 delta.reference，返回一行 SSE 文本：
    data: {...json...}\n
    """
    choices = base_obj.get("choices") or []
    if not choices:
        return ""

    # 确保 delta 字段存在
    delta = choices[0].get("delta") or {}

    # 移除 Qwen 特有的 reasoning_content 字段，保持输出格式纯净
    if "reasoning_content" in delta:
        del delta["reasoning_content"]

    # 只在首条chunk注入reference，后续chunk保持空数组
    delta["reference"] = reference

    choices[0]["delta"] = delta
    base_obj["choices"] = choices

    return "data: " + json.dumps(base_obj, ensure_ascii=False) + "\n"


def _stream_sse_response(response: requests.Response, reference: list):
    """
    流式生成器：
    - 逐行读取上游 SSE
    - 解析 JSON
    - 首条注入完整 reference，后续注入 []
    - 一行一个 `data: {...}\n` 或 `data: [DONE]\n`
    """
    first_chunk = True

    for raw_line in response.iter_lines():
        if not raw_line:
            continue

        line = raw_line.decode().strip()
        if not line:
            continue

        if not line.startswith("data:"):
            continue

        json_text = line[5:].strip()  # 移除 "data: " 前缀

        # 结束标记
        if json_text == "[DONE]":
            yield "data: [DONE]\n"
            break

        try:
            base_obj = json.loads(json_text)
        except Exception:
            # 不是合法 JSON，忽略
            continue

        # 首条带完整 reference，后续统一 []
        if first_chunk:
            ref_for_chunk = reference
            first_chunk = False
        else:
            ref_for_chunk = []

        chunk = _build_sse_chunk(base_obj, ref_for_chunk)
        if chunk:
            yield chunk


def call_llm_for_answer(
        llm_service: Dict[str, Any],
        query: str,
        candidate_docs: List[Dict[str, Any]],
        stream: bool = False
):
    """
    统一 LLM 调用入口。

    - 非流式：返回一个完整的 OpenAI 风格 JSON（已在 message.reference 中注入参考文档）
    - 流式：返回生成器（每次 yield 一行 `data: {...}\n` 或 `data: [DONE]\n`，
      并在 delta.reference 中注入参考文档，首条非空，后续为空数组）
    """

    # 非流式时，强制关掉上游 stream
    if not stream:
        llm_service["stream"] = False

    base_url = llm_service.get("base_url")
    if not base_url:
        raise LLMServiceError("llm_service.base_url missing")

    #url = base_url.rstrip("/") + "/chat/completions"
    url = base_url.strip(" ")
    headers =  {"Authorization": llm_cfg["api_key"], "Host": "msmp-llm.spdbbiz.com"}


    system_prompt = llm_cfg.get(
        "system_prompt",
        "你是一名银行客服，请基于候选内容整合后生成准确、专业的回答。"
    )

    user_prompt = format_prompt(candidate_docs) + f"\n用户问题：{query}"

    payload: Dict[str, Any] = {
        "model": llm_cfg["model_name"],
        "stream": llm_cfg.get("stream", False),
        "messages": [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt},
        ],
        "temperature": llm_cfg.get("temperature", 0.3),
    }

    # 思维链开关
    if llm_cfg.get("is_think"):
        payload["extra"] = {"enable_thoughts": True}

    # 统一构造 reference 对象列表
    reference_list = [
        {
            "doc_id": d.get("doc_id"),
            "chunk_id": d.get("chunk_id"),
            "index_name": "faq_index_v1",
            "source_file": d.get("source_file", "")
        }
        for d in candidate_docs
    ]

    # ---------- 非流式 ----------
    if not stream:
        response = requests.post(url, json=payload, headers=headers, stream=False)
        if response.status_code != 200:
            raise LLMServiceError(response.text)

        data = response.json()

        choices = data.get("choices") or []
        for ch in choices:
            message = ch.get("message")
            if isinstance(message, dict):
                # 移除非标准字段
                if "reasoning_content" in message:
                    del message["reasoning_content"]
                message["reference"] = reference_list
                ch["message"] = message

        return data

    # ---------- 流式 ----------
    response = requests.post(url, json=payload, headers=headers, stream=True)
    if response.status_code != 200:
        raise LLMServiceError(response.text)

    return _stream_sse_response(response, reference_list)