# -*- coding: utf-8 -*-

import json
import requests
import re
from typing import List, Dict, Any
from .log import logger


def extract_user_query(messages: List[Dict[str, Any]], rewritten_query: str = "",
                       expanded_queries: List[str] = []) -> str:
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


def is_index_query(query: str) -> bool:
    """
    检测是否为指标查询
    规则：
    1. 包含"指标"关键词
    2. 或包含特定的金融指标关键词（如"周转率"、"收益率"、"均值"等）
    3. 或包含数据查询模式（如"查询" + "数据"、"查看" + "统计"等）
    """
    if not query:
        return False

    # 转换为小写便于匹配
    query_lower = query.lower()

    # 指标关键词列表
    index_keywords = [
        "指标", "查询", "统计", "数据", "报表", "分析",
        "均值", "平均值", "周转率", "收益率", "利润率",
        "增长率", "同比", "环比", "季度", "年度",
        "资产负债", "现金流", "营收", "利润", "成本"
    ]

    # 检查是否包含指标关键词
    for keyword in index_keywords:
        if keyword in query:
            return True

    # 检查是否包含指标查询模式
    index_patterns = [
        r"查询.*(数据|报表|统计)",
        r"查看.*(数据|报表|统计)",
        r"统计.*(情况|数据)",
        r"分析.*(趋势|变化|对比)",
        r"对比.*(数据|指标)",
        r"今年.*数据",
        r"去年.*数据",
        r"季度.*数据",
        r"年度.*数据"
    ]

    for pattern in index_patterns:
        if re.search(pattern, query):
            return True

    return False


def classify_intent(
        llm_service: Dict[str, Any],
        messages: List[Dict[str, Any]],
        rewritten_query: str = "",
        expanded_queries: List[str] = None,
        intents: List[str] = None,
) -> Dict[str, Any]:
    """
    调用 LLM 进行意图识别
    返回 {"intent_label": "...", "confidence": float}

    新增逻辑：如果检测到指标关键词，优先返回 index_base 意图
    """

    try:
        # 默认 intents
        intent_list = intents or ["open_domain", "knowledge_base", "index_base"]

        # 提取有效输入文本
        query = extract_user_query(messages, rewritten_query, expanded_queries or [])

        # 检查是否为指标查询
        if is_index_query(query):
            logger.info(f"检测到指标查询关键词，query: {query}")
            # 如果支持指标问答意图，优先返回 index_base
            if "index_base" in intent_list:
                return {
                    "intent_label": "index_base",
                    "confidence": 0.95  # 设置较高置信度
                }

        # 构造系统 prompt
        intent_descriptions = []
        if "open_domain" in intent_list:
            intent_descriptions.append('"open_domain": "处理广泛的、非限定领域的通用问题，如闲聊、百科问答等。"')
        if "knowledge_base" in intent_list:
            intent_descriptions.append('"knowledge_base": "基于内部知识库与FAQ内容进行回答，如银行业务咨询、操作指南等。"')
        if "index_base" in intent_list:
            intent_descriptions.append('"index_base": "基于特定的业务指标进行查询和回答，如财务指标、统计数据等。"')

        system_prompt = (
            "你是一个用于意图识别的分类模块，任务是根据输入判断用户问题的意图。\n\n"
            "请参考以下意图描述进行分类：\n"
            f"{', '.join(intent_descriptions)}\n\n"
            "判断规则：\n"
            "1. 如果用户的问题与银行业务相关（如银行卡、信用卡、贷款、App操作、网点业务等），意图为 knowledge_base\n"
            "2. 如果问题与具体的财务指标、统计数据、报表查询相关，意图为 index_base\n"
            "3. 如果问题与银行业务无关，例如闲聊、开放百科问答，则意图为 open_domain\n\n"
            "请根据以下格式返回 JSON：\n"
            '{"intent_label": "xxx", "confidence": 0-1的浮点数}\n'
            "注意：只返回 JSON，不要附加多余解释。"
        )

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

        # 确保意图标签在支持的列表中
        if result_json["intent_label"] not in intent_list:
            logger.warning(f"LLM返回的意图标签不在支持列表中: {result_json['intent_label']}")
            # 默认为 open_domain
            result_json["intent_label"] = "open_domain"
            result_json["confidence"] = 0.5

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