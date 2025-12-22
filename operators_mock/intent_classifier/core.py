# -*- coding: utf-8 -*-

import json
import requests
from typing import List, Dict, Any
from .log import logger

def extract_user_query(messages: List[Dict[str, Any]], rewritten_query: str = "", expanded_queries: List[str] = []) -> str:
    """
    获取有效查询内容：
    优先级：
    1. rewritten_query
    2. expanded_queries[0]
    3. messages 里最后一条 user 的 content
    """
    if rewritten_query:
        return rewritten_query

    if expanded_queries:
        return expanded_queries[0]

    for msg in reversed(messages):
        if msg.get("role") == "user":
            return msg.get("content", "")

    raise ValueError("无法从输入参数中提取有效 query")

def classify_intent(
    llm_service: Dict[str, Any],
    messages: List[Dict[str, Any]],
    rewritten_query: str = "",
    expanded_queries: List[str] = None,
    intents: List[str] = None,  # 修改：将 schema 改为 intents
) -> Dict[str, Any]:
    """
    调用 LLM 进行意图识别
    返回 {"intent_label": "...", "confidence": float}
    """

    try:
        # 默认 intents
        intent_list = intents or ["open_domain", "knowledge_base"]

        # 构造系统 prompt
        system_prompt = (
            "你是一个用于意图识别的分类模块，任务是根据输入判断用户问题的意图。\n"
            "如果用户的问题与银行业务相关（如银行卡、信用卡、贷款、App操作、网点业务等），意图为 knowledge_base。\n"
            "如果问题与银行业务无关，例如闲聊、开放百科问答，则意图为 open_domain。\n"
            "支持的意图类型如下：\n"
            f"{json.dumps(intent_list, ensure_ascii=False)}\n"
            "请根据以下格式返回 JSON：\n"
            '{"intent_label": "xxx", "confidence": 0-1的浮点数}\n'
            "注意：只返回 JSON，不要附加多余解释。"
        )

        # 提取有效输入文本
        query = extract_user_query(messages, rewritten_query, expanded_queries or [])
        llm_input = {"query": query, "expanded_queries": expanded_queries or []}

        logger.info(f"意图识别输入：{llm_input}")

        msgs = [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": f"请判断以下输入的意图：{json.dumps(llm_input, ensure_ascii=False)}"}
        ]

        # 调用 LLM
        result_text = _call_llm(llm_service, msgs)

        # 尝试解析模型输出
        result_json = json.loads(result_text)

        # 基础校验
        if not isinstance(result_json, dict) or "intent_label" not in result_json:
            raise ValueError("LLM 返回结果不符合规范")

        logger.info(f"意图识别结果：{result_json}")
        return result_json

    except Exception as e:
        logger.exception("意图识别失败")
        return {"intent_label": "open_domain", "confidence": 0.0}

def _call_llm(llm_service: Dict[str, Any], messages: List[Dict[str, Any]]) -> str:
    """
    调用 LLM 服务的通用函数
    """
    api_key = llm_service.get("api_key")
    base_url = llm_service.get("base_url")
    model_name = llm_service.get("model_name")

    if not (api_key and base_url and model_name):
        raise ValueError("llm_service 缺少必要字段")

    url = base_url.rstrip("/") + "/chat/completions"
    payload = {
        "model": model_name,
        "messages": messages,
        "stream": False
    }

    headers = {
        "Authorization": f"Bearer {api_key}",
        "Content-Type": "application/json",
    }

    r = requests.post(url, headers=headers, json=payload, timeout=60)

    if r.status_code != 200:
        logger.error(f"LLM request failed: status={r.status_code}, body={r.text}")
        raise Exception(r.text)

    return r.json()["choices"][0]["message"]["content"]