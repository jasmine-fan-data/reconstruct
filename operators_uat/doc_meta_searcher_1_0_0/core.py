
from typing import List, Dict, Any

from knowledge_stats import get_knowledge_stats, list_knowledge_by_category
from log import logger


def _handle_knowledge_stats(states_args: Dict[str, Any], category_arguments: Dict[str, Any], brand_prefix: str, goldendb_config: Dict[str, Any]) -> Dict[str, Any]:
    """处理知识统计"""
    logger.info("【知识统计】 开始获取统计信息...")
    stats = get_knowledge_stats(states_args=states_args, brand_prefix=brand_prefix, goldendb_config=goldendb_config)
    logger.info("【知识统计】 处理完成")

    return {
        "success": True,
        "called_function": "get_knowledge_stats",
        "reasoning": "获取知识统计信息",
        "scene": "knowledge_stats",
        "retrieved_items": stats
    }


def _handle_list_knowledge(states_args, category_args: Dict[str, Any],brand_prefix: str, goldendb_config: Dict[str, Any]) -> Dict[
    str, Any]:
    """处理知识列举"""
    logger.info("【知识列举】 开始获取知识内容...")
    category = str(category_args.get("category", "")).strip()
    if not category:
        logger.error("【参数错误】 缺少必要参数: category")
        return {"success": False, "error": "缺少必要参数: category"}

    limit = int(category_args.get("limit", 10))
    logger.info(f"【查询参数】 类别: {category}, 限制数量: {limit}")
    articles = list_knowledge_by_category(states_args, category, limit=limit, brand_prefix=brand_prefix, goldendb_config=goldendb_config)

    logger.info("【知识列举】 处理完成")
    # 提取items作为retrieved_items
    retrieved_items = articles.get("items", []) if articles.get("success") else []

    return {
        "success": True,
        "called_function": "list_knowledge_by_category",
        "reasoning": f"列举{category}类知识内容",
        "scene": "list_content",
        "retrieved_items": retrieved_items,
    }




