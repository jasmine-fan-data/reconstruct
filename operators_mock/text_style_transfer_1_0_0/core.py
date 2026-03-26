# -*- coding: utf-8 -*-

import requests
from typing import Dict, Any, List


class LLMServiceError(Exception):
    pass


# 兼容项目内log模块和原生logging
try:
    from log import logger
except ImportError:
    import logging

    logger = logging.getLogger(__name__)


def build_messages(
        style_config: str,
        extra_prompt: str,
        history_messages: List[Dict[str, Any]] = None
) -> List[Dict]:
    """
    构造请求大模型的 messages 列表，将历史会话、风格设定系统提示词与当前转换任务组合起来。
    """
    messages = []

    # 1. 映射不同风格的转换逻辑提示词
    style_prompt_map = {
        "formal": (
            "转换为正式商务风格。适用场景：银行公告、监管报告、审批文档、对外函件等正式场合。"
            "语言特点：用词严谨规范、表达专业得体、逻辑清晰条理分明、语气沉稳庄重。"
            "用词要求：使用标准金融术语和商务用语、避免口语化和网络用语、使用完整的句式结构、"
            "适当运用书面语连接词（如'鉴于此''综上所述''特此通知'等）、保持客观中立的表达态度。"
        ),
        "casual": (
            "转换为休闲亲切风格。适用场景：客户服务沟通、营销推广活动、内部团队协作、日常交流等场景。"
            "语言特点：用词轻松自然、语气友好随和、适度口语化表达、拉近距离增进亲和力。"
            "用词要求：使用敬语和礼貌用语（如'您''请''感谢''麻烦'等）、适度使用语气词（如'呢''哦''吧'等）、"
            "避免过于生硬的书面表达、保持专业底线不降低可信度、使用简短易懂的句式、"
            "可根据情境适当使用感叹号和表情符号（但需适度）。"
        ),
        "academic": (
            "转换为学术严谨风格。适用场景：技术白皮书、研究报告、数据分析、项目总结、技术文档等专业场合。"
            "语言特点：逻辑严密论证充分、表述精确客观、条理清晰层次分明、语气专业审慎。"
            "用词要求：使用专业术语和技术词汇、采用规范的定义和表述、引用数据和案例需准确、"
            "避免主观判断和情感色彩、使用'研究表明''数据显示''实证分析'等学术表达、"
            "适当运用被动语态增强客观性、使用完整的论证结构和逻辑连接。"
        ),
        "simple": (
            "转换为通俗易懂风格。适用场景：面向普通客户的业务说明、操作指引、客户教育、常见问题解答等场景。"
            "语言特点：用词简单直白、表达浅显易懂、避免专业术语和复杂句式、贴近日常生活表达。"
            "用词要求：使用日常词汇和常见表达、避免金融专业术语（必要时需解释）、"
            "使用比喻和实例帮助理解、采用短句和简单句式、避免从句套从句的复杂结构、"
            "使用'比如''就像''可以这样理解'等通俗化表达、保持耐心细致的说明语气。"
        ),
        "other": extra_prompt if extra_prompt else "请按照指定的自定义风格要求，完成文本风格精准转换"
    }

    # 获取目标风格提示词（如果传入的风格不在字典中，默认使用 other）
    target_style_prompt = style_prompt_map.get(style_config, style_prompt_map["other"])

    # 构造系统提示词
    system_content = (
        "你是一个专业的文本风格转换助手,专门为银行业务场景提供风格转换服务。\n\n"

        "【转换原则】\n"
        "✅ 必须保留：核心事实、关键数据、专业术语定义、业务逻辑\n"
        "✅ 允许调整：语调语气、用词选择、句式结构、表达方式、语言风格\n"
        "❌ 严格禁止：改变原意、增减关键信息、歪曲事实、篡改数据、改变专业术语的原始含义\n\n"

        f"【目标风格】\n{target_style_prompt}\n\n"

        "【输出要求】\n"
        "1. 直接输出转换后的完整文本,不输出任何解释、引言或客套话\n"
        "2. 保持逻辑连贯和表达流畅,确保转换后的文本自然得体\n"
        "3. 对于涉及合规、风险、监管等内容,保持应有的严谨性和准确性\n"
        "4. 对于客户沟通场景,注意服务态度与专业性的平衡\n"
        "5. 确保转换后的文本符合目标受众的阅读习惯和理解能力\n\n"

        "请严格按照上述要求完成文本风格转换。"
    )
    messages.append({"role": "system", "content": system_content})

    # 2. 插入历史会话 (提供上下文，以便连贯转换)
    if history_messages:
        for msg in history_messages:
            role = msg.get("role")
            content = msg.get("content")
            if role and content:
                messages.append({"role": role, "content": content})

    # 3. 插入当前用户的文本转换指令
    messages.append({"role": "user", "content": f"{target_style_prompt}：\n{messages[-1]['content']}"})

    return messages


def call_llm_for_style_transfer(
        llm_cfg: Dict[str, Any],
        style_config: str,
        extra_prompt: str = "",
        messages: List[Dict[str, Any]] = None
) -> Dict[str, str]:
    """
    真实的文本风格转换 LLM 调用入口（仅支持非流式）。

    :param llm_cfg: 大模型配置（base_url/api_key/model_name等）
    :param style_config: 目标风格配置（formal/casual/academic/simple/other）
    :param extra_prompt: 自定义提示词（style_config为other时生效）
    :param messages: 历史会话消息
    :return: 包含 transfered_text 的字典，对齐业务约定格式
    """
    # 打印参数日志，便于追踪
    logger.info("=== [Real text_styleTransfer] 收到请求 ===")
    logger.info(f"使用模型: {llm_cfg.get('model_name', '未知模型')}")
    logger.info(f"目标风格: {style_config}")
    logger.info(f"自定义提示词: {extra_prompt if extra_prompt else '无'}")
    logger.info(f"历史会话数: {len(messages) if messages else 0}")

    base_url = llm_cfg.get("base_url")
    if not base_url:
        raise LLMServiceError("llm_service.base_url missing")

    url = base_url.rstrip("/")

    headers = {
        "Authorization": "Bearer " + llm_cfg["api_key"],
        "Content-Type": "application/json",
    }

    # 构建带角色的 messages 请求体
    payload_messages = build_messages(style_config, extra_prompt, messages)

    payload = {
        "model": llm_cfg["model_name"],
        "stream": False,  # 强制关闭流式输出
        "messages": payload_messages,
        # 风格转换需要适中的发散性，0.7~0.8 之间较妥
        "temperature": llm_cfg.get("temperature", 0.7),
    }

    try:
        # 发起非流式请求，设置 60 秒超时防止阻塞
        response = requests.post(url, json=payload, headers=headers, timeout=60)

        if response.status_code != 200:
            raise LLMServiceError(f"LLM 风格转换服务请求失败: {response.status_code} - {response.text}")

        data = response.json()

        # 从返回报文中提取纯文本结果
        transfered_text = data["choices"][0]["message"]["content"]

        logger.info("=== [Real text_styleTransfer] 请求成功 ===")
        # 组装给外层的标准格式字典 (字段名对齐旧的Mock约定 transfered_text)
        return {"transfered_text": transfered_text.strip()}

    except requests.exceptions.RequestException as e:
        logger.error(f"网络请求大模型异常: {e}")
        raise LLMServiceError(f"网络请求大模型失败: {str(e)}")
    except (KeyError, IndexError, ValueError) as e:
        logger.error(f"解析响应异常: {e}")
        raise LLMServiceError(f"大模型返回格式异常，无法解析: {str(e)}")