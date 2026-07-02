import requests
import json
from typing import List, Dict, Any
import time
import datetime
import re
from log import logger
from params import *


def chat_listjoin(alist):
    if len(alist)>0:
        tmp = ''
        for i in alist:
            tmp += i['role'] + '：' + i['content'] + '\n'
    else: tmp = ''        
    return tmp


def build_effective_query(
    rewritten_query: str,
    expanded_queries: List[str],
    messages: List[Dict[str, str]]
) -> str:
    """
    构造最终用于 embedding 的 query，优先级：
    1. rewritten_query
    2. expanded_queries[0]
    3. messages 中最后一条 user 的 content
    """

    if rewritten_query:
        return rewritten_query

    if messages:
        user_msgs = [m["content"] for m in messages if m["role"] == "user"]
        query = user_msgs[-1] if user_msgs else ""
        return query
    

    if expanded_queries:
        return expanded_queries[0]

    user_text = ""
    for msg in messages:
        if msg.get("role") == "user":
            user_text = msg.get("content", "")
    if user_text:
        return user_text

    raise ValueError("无法从 inputs 中解析出有效的 query")

def remove_think_tags(text):
    """
    去除 <think>...</think> 标签及其内容
    """
    # 使用非贪婪匹配删除 <think>...</think> 标签及其中内容
    text = re.sub(r'<think>[\s\S]*?</think>', '', text, flags=re.DOTALL)

    return text.strip()
def chat_listjoin(alist):
    tmp = ''
    for i in alist:
        tmp += i['role'] + '：' + i['content'] + '\n'
    return tmp    


def llm_text(system_prompt, user_prompt, llm_service, log_prefix):

    # 大模型首选接口
    try:
        
        url = llm_service["base_url"]
        headers = {"Authorization": llm_service["api_key"], "Host": "msmp-llm.spdbbiz.com","Content-Type":"application/json"}
        model_name = llm_service["model_name"]
        logger.info(log_prefix + '使用大模型接口：' + str(url))
        request_body = {
            "model": model_name,
            "messages": [
                {
                    "role": "system",
                    "content": system_prompt
                },
                {
                    "role": "user",
                    "content": user_prompt
                }
            ],
            "stream": False, "temperature": 0.001,
            "top_p": 1.0}

        logger.info(
            log_prefix + "大模型url：" + str(url) + "；headers：" + str(headers) + "；request_body：" + str(request_body))
        logger.info(log_prefix + "大模型提示词字数：" + str(len(system_prompt)+len(user_prompt)))

        request_body_json = json.dumps(request_body)
        response_text = requests.post(url, headers=headers, data=request_body_json, stream=False)
        logger.info(log_prefix + "大模型response_text.status_code: " + str(response_text.status_code))

        response = json.loads(response_text.text)
        logger.info(log_prefix + "大模型response_text.text: " + str(response))

        text = response['choices'][0]['message']['content']
    except Exception as e:
        logger.error(log_prefix + f'{e}')
    return text


def my_stream(system_prompt, user_prompt, doc_reference_list, default_answer, recom_qa, request_receive_time, llm_service,
              log_prefix):
    my_stream_starttime = datetime.datetime.now()

    try:
        # 如prompt不为空，则调用大模型回复
        if len(user_prompt) > 0:

            # 将doc_reference_list形成json
            doc_reference_json = doc_reference_list
            # 调用大模型
            llm_answer = llm_text(system_prompt, user_prompt, llm_service, log_prefix)
            # 拼接推荐qa
            llm_answer = llm_answer + recom_qa

            logger.info(log_prefix + 'llm回复：' + f'{llm_answer}')

        # 如没有找到相关知识，返回兜底回复
        else:
            logger.info(log_prefix + '没有找到相关知识，返回兜底回复')

            # 参考文件json为空
            doc_reference_json = []
            # 兜底回复
            llm_answer = default_answer

            logger.info(log_prefix + '兜底回复：'+llm_answer)


    except Exception as e:
        logger.error(log_prefix + 'my_stream 运行失败')
        logger.error(log_prefix + f'{e}')

        # 参考文件json为空
        doc_reference_json = []
        # 兜底回复
        llm_answer = default_answer

        logger.info(log_prefix + '兜底回复：' + llm_answer)


    my_stream_endtime = datetime.datetime.now()
    llm = round((my_stream_endtime - my_stream_starttime).total_seconds(), 2)
    logger.info(log_prefix + 'llm生成回答耗时' + f'{llm}' + '秒')

    whole_process = round((my_stream_endtime - request_receive_time).total_seconds(), 2)
    logger.info(log_prefix + '回答结束，全流程耗时' + f'{whole_process}' + '秒')
    # print(log_prefix + '全流程耗时' + f'{whole_process}' + '秒')

    return doc_reference_json, llm_answer

