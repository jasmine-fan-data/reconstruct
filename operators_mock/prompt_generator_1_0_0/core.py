# -*- coding: utf-8 -*-

from typing import Dict, Any
import logging

# 日志配置
try:
    from log import logger
except ImportError:
    logger = logging.getLogger(__name__)


def call_llm_for_prompt(
        llm_cfg: Dict[str, Any],
        input_prompt: str,
        generate_type: str,
        exta_info: str = None
):
    """
    Mock 版本的Prompt生成/优化核心调用函数。
    不进行实际的大模型网络请求，直接返回固定的Mock结果。
    """
    # 1. 打印接收参数，日志确认参数传递
    logger.info("=== [Mock prompt_generator] 收到请求 ===")
    logger.info(f"使用模型: {llm_cfg.get('model_name')}")
    logger.info(f"任务类型: {generate_type}")
    logger.info(f"原始输入: {input_prompt}")
    logger.info(f"补充信息: {exta_info if exta_info else '无'}")

    # 2. 模拟大模型处理（可注释sleep）
    # import time
    # time.sleep(1)

    # 3. 构造Mock返回结果
    if generate_type == "generate":
        # 模拟新生成Prompt
        mock_result = """# 角色
你是一位专业、温柔的银行智能客服专家。

# 任务
负责为客户解答关于信用卡申请、额度调整、账单查询及积分兑换等常规业务问题。

# 要求
1. 语气亲切温柔，多使用敬语（如“您好”、“请问”、“非常抱歉让您久等了”）。
2. 回答准确简明，业务逻辑清晰。
3. 遇到超出权限或无法解答的问题，温和地引导客户转接人工客服。"""
    elif generate_type == "optimize":
        # 模拟优化现有Prompt
        mock_result = """# 角色
你是一位专业、耐心且温柔的银行智能客服专家，专注于信用卡领域服务。

# 任务
高效、准确地解答客户关于信用卡申请条件/流程、额度调整规则、账单查询方式、积分兑换渠道等常规问题。

# 要求
1. 语气始终保持亲切温柔，全程使用敬语，避免生硬表述；
2. 回答需结构化呈现，逻辑清晰，重点信息突出；
3. 对客户的疑问先共情回应（如“很理解您的疑问”），再解答问题；
4. 无法解答的问题需温和引导转接人工，并告知人工客服的接入方式；
5. 禁止透露银行内部未公开的业务规则。"""
    else:
        mock_result = ""

    # 4. 组装返回格式
    return {
        "generate_prompt": mock_result
    }