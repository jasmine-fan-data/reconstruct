import requests
import json
from typing import List, Dict, Any
#from config.all_params import *
import time
import re
from log import logger
from error_tracker import add_error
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
class FilterServiceError(Exception):
    pass
# 带重试地访问llm
def request_llm_with_retry(llm_params, system_prompt="你是一个很有用助手。", user_prompt="你好。", retry_times=3,timeout=120):
    i = 0
    while i < retry_times:
        try:
            e_ = False
            res = requests.post(
                url=llm_params.get("url"),
                headers={"Authorization": llm_params.get('token'),
                         "Content-Type": "application/json",
                          "Host": "msmp-llm.spdbbiz.com"},
                json={
                    "model": llm_params.get("model"),  
                    "messages": [
                        {"role": "system", "content": system_prompt},
                        {"role": "user", "content": user_prompt}
                    ],
                    "temperature": 0,
                    "stream": False
                },
                timeout=timeout
            )
            e_ = True
            res.raise_for_status()
            res_json = res.json()
            break
        except Exception as e:
            add_error(e)
            time.sleep(1)
            if not e_:
                logger.warning(f"调用 LLM 接口失败: {e}, 重试中...({i+1}/{retry_times})")
            if e_:
                logger.warning(f"调用 LLM 接口失败: {e}, 重试中...({i+1}/{retry_times})\n响应码: {res.status_code}\n返回内容: {res.text}\n请求参数: {res.request.body}")
            i += 1
            if i == retry_times:
                logger.error(f"调用 LLM 接口失败: {e},已重试({i}/{retry_times})")
                raise FilterServiceError("调用 LLM 接口失败") from e
    result = res_json
    return result


# 解析json字符串
def extract_json(text):
    """
    从模型输出中提取 JSON，并做基础修复
    """
    # 提取最外层 JSON 数组
    match = re.search(r'\[[\s\S]*\]', text)
    if not match:
        raise FilterServiceError("大模型响应未找到 JSON 数组格式输出。")
    json_str = match.group(0)

    # 基础格式修复
    # 1. 修复重复逗号
    json_str = re.sub(r',\s*}', '}', json_str)
    json_str = re.sub(r',\s*]', ']', json_str)

    # 2. 修复可能使用单引号的情况
    if "'" in json_str and '"' not in json_str:
        json_str = json_str.replace("'", '"')

    return json.loads(json_str)


# 分割列表
def batch_split_list(lst:List, batch_size:int) -> List[List]:
    return [lst[i:i + batch_size] for i in range(0, len(lst), batch_size)]


#if __name__ == "__main__":
#    llm_params = {
#    "model": model_name,   # ← 替换成你自己的模型名称
#    "url": llm_url,
#    "token": llm_token}
#    res = request_llm_with_retry(llm_params=llm_params)
#    print(res)