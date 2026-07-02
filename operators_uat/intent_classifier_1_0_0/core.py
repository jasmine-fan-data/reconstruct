# -*- coding: utf-8 -*-

import json
import requests
from typing import List, Dict, Any
from log import logger
import datetime
#from mock_api import common_reply, model_answer, my_stream, process_rec_questions
from params import *
import time
import re
from utils import *

# 内置意图描述
BUILTIN_INTENT_DESCRIPTIONS = {
    "open_domain": ["如果问题与银行业务无关，例如闲聊、开放百科问答，则意图为 open_domain"],
    "index_base": ["如果用户的问题与银行指标数据相关（如存款余额、经济增加值、公司财富中收、资本成本、非息净收入等），意图为 index_base"],
    "knowledge_base": [
        "如果用户的问题与银行、金融业务相关（如银行卡、信用卡、贷款、App操作、网点业务、担保等），意图为 knowledge_base；",
        "如果用户的问题与金融同业、行业、浦银制度相关（如中国太保、保险、浦银制度、精英贷等），意图为 knowledge_base；"
    ]
}

# 内置意图描述
BUILTIN_INTENT_FEW_SHOTS = {
    "open_domain": [{"query": "今天天气如何"}], 
    "index_base": [
        {"query": "浦发境内的发行单位大额存单"}, 
        {"query": "木片加工业2024年的净利润是多少"}
    ],
    "knowledge_base": [{"query": "金融企业在数据合作生态中实现共赢的方法"}]
}

def _build_descriptions_text(intent_list: List[str], custom_intents: List[Dict[str, Any]]) -> str:
    """
    构建意图描述文本

    Args:
        intent_list: 内置意图列表
        custom_intents: 自定义意图配置列表

    Returns:
        意图描述文本
    """
    descriptions = []

    # 添加内置意图描述
    for intent in intent_list:
        if intent in BUILTIN_INTENT_DESCRIPTIONS:
            desp = '\n'.join(BUILTIN_INTENT_DESCRIPTIONS[intent])
            descriptions.append(f'"{intent}": "{desp}"')

    # 添加自定义意图描述
    for custom_intent in custom_intents:
        label = custom_intent.get("label", "")
        description = custom_intent.get("description", "")
        name = custom_intent.get("name", "")
        if label and description:
            desc_text = f"{name}，{description}" if name else description
            descriptions.append(f'"{label}": "{desc_text}"')

    return "\n".join(descriptions)

def _build_few_shots_text(intent_list: List[str], custom_intents: List[Dict[str, Any]]) -> str:
    """
    构建 few_shots 示例文本

    Args:
        custom_intents: 自定义意图配置列表

    Returns:
        few_shots 示例文本
    """
    examples = []

    # 添加内置意图示例
    for intent in intent_list:
        if intent in BUILTIN_INTENT_FEW_SHOTS:
            for shot in BUILTIN_INTENT_FEW_SHOTS[intent]:
                query = shot.get("query", "")
                if query:
                    examples.append(f'- 问题："{query}" -> 意图：{intent}')

    # 添加自定义意图示例
    for custom_intent in custom_intents:
        label = custom_intent.get("label", "")
        few_shots = custom_intent.get("few_shots", [])

        if label and few_shots:
            for shot in few_shots:
                query = shot.get("query", "")
                if query:
                    examples.append(f'- 问题："{query}" -> 意图：{label}')

    if examples:
        return "示例：\n" + "\n".join(examples)

    return ""

def classify_intent(
    llm_service: Dict[str, Any],
    messages: List[Dict[str, Any]],
    rewritten_query: str = "",
    expanded_queries: List[str] = None,
    intents: Dict[str, Any] = None,
    custom_intents: Dict[str, Any] = None,
    log_prefix: str  =""
) -> Dict[str, Any]:
    """
    调用 LLM 进行意图识别
    返回 {"intent_label": "...", "confidence": float}
    """
    starttime = datetime.datetime.now()
    try:
        # 默认 schema
        intents_schema = intents.copy() 
        for custom_intent in custom_intents:
            label = custom_intent.get("label", "")
            intents_schema.append(label)

        # prompt_dict = {
        #     "index_base": ("如果用户的问题与银行指标数据相关（如存款余额、经济增加值、公司财富中收、资本成本、非息净收入等），意图为 index_base；\n"),
        #     "open_domain": ("如果问题与银行业务无关，例如闲聊、开放百科问答，则意图为 open_domain；\n"),
        #     "knowledge_base": (
        #         "如果用户的问题与银行、金融业务相关（如银行卡、信用卡、贷款、App操作、网点业务、担保等），意图为 knowledge_base；\n",
        #         "如果用户的问题与金融同业、行业、浦银制度相关（如中国太保、保险、浦银制度、精英贷等），意图为 knowledge_base；\n"
        #     )
        # }
        
        # shot_dict = {
        #     "index_base": (
        #         "例如“浦发境内的发行单位大额存单”，意图是index_base；\n",
        #         "例如“木片加工业2024年的净利润是多少”，意图是index_base；\n"
        #     ),
        #     "knowledge_base": ("“金融企业在数据合作生态中实现共赢的方法”，意图是knowledge_base；\n"),
        #     "open_domain": ("“今天天气如何”，意图是open_domain；\n")
        # }

        # prompt_str = '\n\n'.join([item+'：'+''.join(prompt_dict[item]) for item in prompt_dict if item in intent_schema])
        # shot_str = '\n\n'.join([item+'示例：'+''.join(shot_dict[item]) for item in shot_dict if item in intent_schema])

        # 拼接用户自定义意图

        descriptions_str = _build_descriptions_text(intents, custom_intents)
        shots_str = _build_few_shots_text(intents, custom_intents)

        # 构造系统 prompt
        system_prompt = (
            "你是一个用于意图识别的分类模块，任务是根据输入判断用户问题的意图。需从支持的意图类型中选择一个\n"
            "意图类型的描述如下：\n"
            f"{descriptions_str}\n"
            "识别示例如下：\n"
            f"{shots_str}\n"
            "支持的意图类型如下：\n"
            f"{json.dumps(intents_schema, ensure_ascii=False)}\n"
            "请根据以下格式返回 JSON：\n"
            '{"intent_label": "xxx", "confidence": 0-1的浮点数}\n'
            "注意：只返回 JSON，不要附加多余解释。"

        )

        print(system_prompt)
        ## 提取有效输入文本
        #query = extract_user_query(messages, rewritten_query, expanded_queries or [])
        # 构造query：按优先级获取最佳重排用查询
        query = build_effective_query(rewritten_query, expanded_queries, messages)
        llm_input = {"query": query, "expanded_queries": expanded_queries or []}
        msg_input = chat_listjoin(messages)
        logger.info(f"意图识别输入：{llm_input}")

    
        # 拼接提示词
        d_system_prompt_input = system_prompt#.format(today=today)
        #reference_str = ""
        #for i, context_item in enumerate(candidate_docs):
        #    temp_content = context_item['metadata']['corpus']
        #    reference_str = "{}\n【知识{}】\n{}".format(reference_str, i + 1, temp_content)
        d_user_prompt_input = msg_input

        # 大模型根据检索后知识进行回答
        final_result = my_stream('/no_think'+d_system_prompt_input, '/no_think'+d_user_prompt_input, [],
                                 break_down_answer, '', starttime, llm_service, log_prefix )
        res_content = remove_think_tags(final_result[1])
        #new_query_json = json.loads(new_query_result.replace('\'', '\"'))
        result_json = json.loads(re.sub(r'^[^{]*|[^}]*$', '', res_content))

        print(result_json)

        ## 基础校验
        if not isinstance(result_json, dict) or "intent_label" not in result_json:
            raise ValueError("LLM 返回结果不符合规范")
#
        logger.info(f"意图识别结果：{result_json}")
        return result_json

    except Exception as e:
        logger.exception("意图识别失败")
        return {"intent_label": "open_domain", "confidence": 0.0}


