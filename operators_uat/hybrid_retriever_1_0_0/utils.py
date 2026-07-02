import requests
import json
from typing import List, Dict, Any
#from config.all_params import *
import time
import re
from log import logger
import traceback
import inspect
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

ERRORS = []


def add_error(e):
    frame = inspect.stack()[1]
    ERRORS.append({
        "where": f"{frame.filename}:{frame.lineno}",
        "type": type(e).__name__,
        "msg": str(e),
        "stack": traceback.format_exception(type(e), e, e.__traceback__)
    })


def get_errors_str():
    if not ERRORS:
        return ""
    return json.dumps(ERRORS,ensure_ascii=False)


def clear_errors():
    ERRORS.clear()        