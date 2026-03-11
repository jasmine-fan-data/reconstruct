# -*- coding: utf-8 -*-

from typing import Dict, Any, List

# 假设项目中存在 log 模块，这里为了保持和 main.py 一致直接引入
try:
    from log import logger
except ImportError:
    import logging

    logger = logging.getLogger(__name__)


def call_llm_for_polish(
        llm_cfg: Dict[str, Any],
        input_text: str,
        polish_prompt: str,
        messages: List[Dict[str, Any]] = None
):
    """
    Mock 版本的文本润色核心调用函数。
    不进行实际的大模型网络请求，直接返回固定的润色结果。
    """

    # 1. 简单打印一下接收到的参数，方便在日志中确认参数传递正常
    logger.info("=== [Mock text_polisher] 收到请求 ===")
    logger.info(f"使用模型: {llm_cfg.get('model_name')}")
    logger.info(f"提示词: {polish_prompt}")
    logger.info(f"待润色文本: {input_text}")
    logger.info(f"历史会话数: {len(messages) if messages else 0}")

    # 2. 模拟大模型处理的时间（如果是完全的 mock，可以直接跳过 sleep）
    # import time
    # time.sleep(1)

    # 3. 构造 Mock 返回结果
    # 这里模拟把口语化的 "这个方案还行，就是有些细节没讲清楚，还需要再改改。"
    # 润色为商务正式的表达
    mock_polished_result = "该方案总体具备可行性，但部分细节仍有待进一步明确与完善。"

    # 4. 组装成约定的字典格式返回给 main.py
    return {
        "polished_text": mock_polished_result
    }