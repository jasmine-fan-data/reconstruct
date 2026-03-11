# -*- coding: utf-8 -*-

import re
from typing import Dict, Any, List, Optional, Tuple

try:
    from log import logger
except ImportError:
    import logging

    logger = logging.getLogger(__name__)


def check_private_info(text: str) -> Tuple[bool, Optional[str]]:
    """
    检测文本中的隐私信息（身份证号为例）
    :param text: 待检测文本
    :return: (是否包含隐私信息, 拦截原因/None)
    """
    # 身份证号正则（简单匹配18位）
    id_card_pattern = re.compile(r'\d{17}[\dXx]|\d{15}')
    if id_card_pattern.search(text):
        return True, f"触发隐私信息（private_info）规则：包含身份证号码"

    # 可扩展其他隐私信息检测（手机号、银行卡号等）
    return False, None


def check_sensitive_words(text: str, custom_sensitive_words: List[str]) -> Tuple[bool, Optional[str]]:
    """
    检测文本中的敏感词
    :param text: 待检测文本
    :param custom_sensitive_words: 用户自定义敏感词列表
    :return: (是否包含敏感词, 拦截原因/None)
    """
    # 内置敏感词库（可扩展）
    builtin_sensitive_words = ["违法", "暴力", "色情"]
    all_sensitive_words = builtin_sensitive_words + custom_sensitive_words

    matched_words = []
    for word in all_sensitive_words:
        if word and word in text:
            matched_words.append(word)

    if matched_words:
        return True, f"触发敏感词（sensitive_words）规则：包含敏感词 {','.join(matched_words)}"

    # 复杂语义敏感词可调用LLM判定（此处为Mock逻辑）
    llm_sensitive_check = False  # 实际场景替换为LLM调用逻辑
    if llm_sensitive_check:
        return True, "触发敏感词（sensitive_words）规则：LLM判定文本包含敏感语义"

    return False, None


def call_llm_for_safety_check(
        llm_cfg: Dict[str, Any],
        input_text: str,
        safety_config: List[Dict[str, str]],
        sensitive_word_list: str = ""
) -> Dict[str, Any]:
    """
    安全护栏核心处理函数
    :param llm_cfg: LLM配置信息
    :param input_text: 待校验文本
    :param safety_config: 安全校验规则配置
    :param sensitive_word_list: 用户自定义敏感词列表（逗号分隔）
    :return: 安全校验结果
    """
    # 1. 打印参数日志
    logger.info("=== [safety_guardrails] 收到安全校验请求 ===")
    logger.info(f"使用模型: {llm_cfg.get('model_name')}")
    logger.info(f"待校验文本: {input_text}")
    logger.info(f"启用的安全规则: {[item.get('safetyconfig') for item in safety_config]}")
    logger.info(f"自定义敏感词: {sensitive_word_list}")

    # 2. 初始化结果
    unsafe_text = None
    safe_text = None
    custom_sensitive_words = [word.strip() for word in sensitive_word_list.split(",") if word.strip()]

    # 3. 遍历安全规则执行校验
    for rule in safety_config:
        rule_type = rule.get("safetyconfig")

        # 隐私信息校验
        if rule_type == "private_info":
            has_private_info, reason = check_private_info(input_text)
            if has_private_info:
                unsafe_text = {
                    "text": input_text,
                    "reason": reason
                }
                break

        # 敏感词校验
        if rule_type == "sensitive_words":
            has_sensitive_word, reason = check_sensitive_words(input_text, custom_sensitive_words)
            if has_sensitive_word:
                unsafe_text = {
                    "text": input_text,
                    "reason": reason
                }
                break

    # 4. 判定最终结果
    if unsafe_text:
        logger.info(f"文本校验不通过: {unsafe_text['reason']}")
        result = {
            "unsafe_text": [unsafe_text],
            "safe_text": None
        }
    else:
        logger.info("文本校验通过")
        result = {
            "unsafe_text": None,
            "safe_text": input_text
        }

    return result