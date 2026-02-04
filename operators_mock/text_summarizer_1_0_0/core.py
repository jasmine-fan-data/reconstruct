# -*- coding: utf-8 -*-
"""
文本归纳总结算子核心逻辑

对长文本或多段内容进行语义压缩与重点提炼。
支持摘要型总结和要点型总结两种模式。
"""

import json
from typing import Dict, Any, List
from loguru import logger


def generate_summary(
    summary_type: str,
    content: List[Dict[str, str]],
    llm_service: Dict[str, str],
    summary_config: Dict[str, Any] = None
) -> Dict[str, Any]:
    """
    生成文本总结（Mock 实现）

    Args:
        summary_type: 总结类型（summary 或 tree）
        content: 待总结的文档内容列表
        llm_service: LLM 服务配置（未使用，保留接口）
        summary_config: 总结配置参数（未使用，保留接口）

    Returns:
        Dict: 包含总结结果的字典
    """
    logger.info(f"开始生成 {summary_type} 类型总结，文档数量: {len(content)}")

    # 根据 summary_type 生成不同类型的总结
    if summary_type == "summary":
        result = _generate_abstract_summary(content)
    elif summary_type == "tree":
        result = _generate_tree_summary(content)
    else:
        raise ValueError(f"不支持的总结类型: {summary_type}，仅支持 'summary' 或 'tree'")

    logger.info(f"总结生成完成")
    return result


def _generate_abstract_summary(content: List[Dict[str, str]]) -> Dict[str, Any]:
    """
    生成摘要型总结（Mock 实现）

    Args:
        content: 文档内容列表

    Returns:
        Dict: 摘要型总结结果
    """
    summary_list = []

    for doc in content:
        doc_name = doc.get("doc_name", "未知文档")
        doc_content = doc.get("content", "")

        # Mock: 固定返回摘要型总结
        mock_summary = {
            "doc_name": doc_name,
            "summary": _extract_mock_summary(doc_content)
        }
        summary_list.append(json.dumps(mock_summary, ensure_ascii=False))

    return {
        "success": True,
        "summary_type": "summary",
        "summary": summary_list,
        "tree_summary": []
    }


def _generate_tree_summary(content: List[Dict[str, str]]) -> Dict[str, Any]:
    """
    生成要点型总结（Mock 实现）

    Args:
        content: 文档内容列表

    Returns:
        Dict: 要点型总结结果
    """
    tree_summary_list = []

    for doc in content:
        doc_name = doc.get("doc_name", "未知文档")

        # Mock: 固定返回要点型总结（树形结构）
        mock_tree_summary = {
            "doc_name": doc_name,
            "key_points": [
                {
                    "level": 1,
                    "title": "核心要点",
                    "children": [
                        {
                            "level": 2,
                            "title": "主要观点",
                            "content": "这是从文档中提取的主要观点和结论"
                        },
                        {
                            "level": 2,
                            "title": "关键信息",
                            "content": "文档包含的重要信息和数据"
                        }
                    ]
                },
                {
                    "level": 1,
                    "title": "总结建议",
                    "children": [
                        {
                            "level": 2,
                            "title": "行动建议",
                            "content": "基于文档内容提出的具体建议和行动项"
                        }
                    ]
                }
            ]
        }
        tree_summary_list.append(json.dumps(mock_tree_summary, ensure_ascii=False))

    return {
        "success": True,
        "summary_type": "tree",
        "summary": [],
        "tree_summary": tree_summary_list
    }


def _extract_mock_summary(text: str) -> str:
    """
    从文本中提取摘要（Mock 实现）

    Args:
        text: 原始文本

    Returns:
        str: 摘要文本
    """
    # 如果文本为空，返回默认摘要
    if not text or not text.strip():
        return "该文档内容为空，无法生成摘要。"

    # Mock: 根据文本长度生成不同摘要
    text_length = len(text)

    if text_length < 50:
        return text
    elif text_length < 200:
        return f"本文档主要阐述了核心观点，包含关键信息和重要结论。内容涵盖：{text[:50]}..."
    else:
        return f"本文档详细描述了相关主题的核心内容和要点。主要包括以下几个方面：（1）背景与现状分析；（2）核心观点与主要发现；（3）结论与建议。文档内容丰富，提供了全面的信息和深入的分析。"
