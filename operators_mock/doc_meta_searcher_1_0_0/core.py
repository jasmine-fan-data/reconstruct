# -*- coding: utf-8 -*-

from typing import Dict, Any, List

from log import logger


MOCK_RETRIEVED_ITEMS: List[Dict[str, str]] = [
    {
        "doc_id": "66da7a5d-8151-4938-951a-683989135606",
        "doc_name": "制造业行业分析报告2025",
        "meta_data": (
            "{\"category\": \"行业\", \"department\": \"总行普惠金融部\", \"create_time\": \"2025-03-15\", "
            "\"file_type\": \".docx\", \"file_size\": \"2.5MB\", \"author\": \"张三\"}"
        ),
    },
    {
        "doc_id": "77ea8b6e-9262-5a49-a62b-794a89246717",
        "doc_name": "零售业市场调研报告",
        "meta_data": (
            "{\"category\": \"行业\", \"department\": \"总行普惠金融部\", \"create_time\": \"2025-05-20\", "
            "\"file_type\": \".docx\", \"file_size\": \"1.8MB\", \"author\": \"李四\"}"
        ),
    },
    {
        "doc_id": "88fb9c7f-a373-6b5a-b73c-8a5b9a357828",
        "doc_name": "农业行业发展趋势分析",
        "meta_data": (
            "{\"category\": \"行业\", \"department\": \"总行普惠金融部\", \"create_time\": \"2025-08-10\", "
            "\"file_type\": \".docx\", \"file_size\": \"3.2MB\", \"author\": \"王五\"}"
        ),
    },
]

MOCK_STATS_SUMMARY: List[Dict[str, Any]] = [
    {"knowledge_type": "total", "type_count": 493},
    {"knowledge_type": "行业", "type_count": 493},
    {"knowledge_type": "制度", "type_count": 236},
    {"knowledge_type": "案例", "type_count": 147},
    {"knowledge_type": "产品", "type_count": 13},
    {"knowledge_type": "流程", "type_count": 11},
]


def build_mock_data(fn_name: str) -> Dict[str, Any]:
    """
    构造文档元信息查询的 mock 数据。

    Args:
        fn_name: 调用的函数名称（list_knowledge_by_category/get_knowledge_stats）
    """
    if fn_name == "list_knowledge_by_category":
        return {
            "success": True,
            "called_function": fn_name,
            "reasoning": "list_content",
            "retrieved_items": MOCK_RETRIEVED_ITEMS,
            "stats_summary": [],
        }

    if fn_name == "get_knowledge_stats":
        return {
            "success": True,
            "called_function": fn_name,
            "reasoning": "stats_data",
            "retrieved_items": [],
            "stats_summary": MOCK_STATS_SUMMARY,
        }

    logger.error(f"未知的函数名称: {fn_name}")
    raise ValueError(f"未知的函数名称: {fn_name}")
