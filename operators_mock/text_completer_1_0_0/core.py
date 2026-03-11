# -*- coding: utf-8 -*-

from typing import Dict, Any, List

# 保持和原算子一致的日志引入逻辑（兼容项目内log模块和原生logging）
try:
    from log import logger
except ImportError:
    import logging

    logger = logging.getLogger(__name__)


def call_llm_for_complete(
        llm_cfg: Dict[str, Any],
        input_text: str,
        complete_prompt: str,
        messages: List[Dict[str, Any]] = None
):
    """
    Mock 版本的文本补全核心调用函数。
    不进行实际的大模型网络请求，模拟文本补全逻辑并返回固定结果。

    :param llm_cfg: 大模型配置（base_url/api_key/model_name等）
    :param input_text: 待补全的原始文本
    :param complete_prompt: 补全用提示词
    :param messages: 历史会话消息（可选）
    :return: 包含completed_text的字典，对齐业务约定格式
    """

    # 1. 打印参数日志（和原润色算子保持一致的日志粒度）
    logger.info("=== [Mock text_completer] 收到请求 ===")
    logger.info(f"使用模型: {llm_cfg.get('model_name', '未知模型')}")
    logger.info(f"补全提示词: {complete_prompt}")
    logger.info(f"待补全文本: {input_text}")
    logger.info(f"历史会话数: {len(messages) if messages else 0}")

    # 2. 模拟大模型处理延迟（可选，注释保留便于后续扩展）
    # import time
    # time.sleep(1)

    # 3. 模拟文本补全核心逻辑
    # 针对典型场景（项目总结开头）做固定补全，贴合demo_input的输入场景
    mock_complete_result = ""
    if "本季度项目推进，取得了一定成果，" in input_text:
        mock_complete_result = (
            "本季度项目推进有序落地，取得了一定成果，核心功能模块已完成开发与联调，"
            "关键性能指标达到预期标准。在跨部门协作下，项目进度符合整体规划，同时也识别出"
            "部分待优化的环节，后续将针对性制定改进方案，确保项目全周期高质量交付。"
        )
    # 补充其他典型场景的Mock（可选，提升覆盖度）
    elif "这个方案还行，就是有些细节没讲清楚，还需要再改改。" in input_text:
        mock_complete_result = (
            "这个方案还行，整体框架具备可行性，就是有些细节未阐述清晰、落地路径不够明确，"
            "还需要结合业务实际场景进一步优化调整，补充具体的执行细则和风险应对措施，确保方案可落地、可验证。"
        )
    # 默认补全逻辑（兜底）
    else:
        mock_complete_result = f"{input_text}经综合评估，相关工作已按计划推进，后续将持续跟进落地效果，及时解决执行过程中出现的各类问题，保障目标如期达成。"

    # 4. 严格对齐返回格式（和原润色算子一致：返回包含核心字段的字典）
    return {
        "completed_text": mock_complete_result
    }