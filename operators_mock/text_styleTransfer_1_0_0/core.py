# -*- coding: utf-8 -*-

from typing import Dict, Any, List

# 兼容项目内log模块和原生logging
try:
    from log import logger
except ImportError:
    import logging

    logger = logging.getLogger(__name__)


def call_llm_for_style_transfer(
        llm_cfg: Dict[str, Any],
        input_text: str,
        style_config: str,
        extra_prompt: str = "",
        messages: List[Dict[str, Any]] = None
):
    """
    Mock 版本的文本风格转换核心调用函数。
    不进行实际的大模型网络请求，模拟风格转换逻辑并返回固定结果。

    :param llm_cfg: 大模型配置（base_url/api_key/model_name等）
    :param input_text: 待风格转换的原始文本
    :param style_config: 目标风格配置（formal/casual/academic/simple/other）
    :param extra_prompt: 自定义提示词（style_config为other时生效）
    :param messages: 历史会话消息
    :return: 包含transfered_text的字典，对齐业务约定格式
    """

    # 打印参数日志，便于校验参数传递
    logger.info("=== [Mock text_styleTransfer] 收到请求 ===")
    logger.info(f"使用模型: {llm_cfg.get('model_name', '未知模型')}")
    logger.info(f"目标风格: {style_config}")
    logger.info(f"自定义提示词: {extra_prompt if extra_prompt else '无'}")
    logger.info(f"待转换文本: {input_text}")
    logger.info(f"历史会话数: {len(messages) if messages else 0}")

    # 模拟不同风格的转换逻辑
    style_prompt_map = {
        "formal": "将文本转换为正式商务风格，用词严谨、表达专业，符合商务沟通规范",
        "casual": "将文本转换为休闲亲切风格，用词轻松、语气友好，贴近日常口语表达",
        "academic": "将文本转换为学术严谨风格，逻辑清晰、用词规范，符合学术写作要求",
        "simple": "将文本转换为通俗易懂风格，用词简单、表达直白，适合普通大众理解",
        "other": extra_prompt if extra_prompt else "自定义风格转换"
    }
    logger.info(f"最终使用提示词: {style_prompt_map[style_config]}")

    # 模拟核心转换结果（贴合示例场景）
    mock_transfer_result = ""
    if input_text == "您的信用卡已逾期90天，已被系统冻结。请立即结清欠款，否则将影响个人征信记录。":
        mock_transfer_result = "实在抱歉给您带来困扰了，尊敬的客户。这边查看到您的信用卡目前逾期了90天，所以暂时被系统冻结了哦。为了避免对您宝贵的个人征信产生不良影响，建议您尽快结清一下欠款呢，非常感谢您的理解与配合~"
    else:
        # 通用风格转换兜底逻辑
        style_suffix = {
            "formal": "（正式商务风格）",
            "casual": "（休闲亲切风格）",
            "academic": "（学术严谨风格）",
            "simple": "（通俗易懂风格）",
            "other": "（自定义风格）"
        }
        mock_transfer_result = f"{input_text}【已转换为{style_suffix[style_config]}】"

    # 组装约定格式返回
    return {
        "transfered_text": mock_transfer_result
    }