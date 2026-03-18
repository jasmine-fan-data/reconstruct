# -*- coding: utf-8 -*-

from typing import Dict, List, Any, Union
import operator as op
import json

# 假设项目中存在 log 模块，这里为了保持和 main.py 一致直接引入
try:
    from log import logger
except ImportError:
    import logging

    logger = logging.getLogger(__name__)

# 操作符映射，支持常见的比较操作
OPERATOR_MAP = {
    "==": op.eq,
    "!=": op.ne,
    ">": op.gt,
    ">=": op.ge,
    "<": op.lt,
    "<=": op.le,
    "in": lambda x, y: x in y,
    "not in": lambda x, y: x not in y
}

# --- 新增：核心递归判断函数 ---
def _evaluate_doc_against_filter(doc: Dict[str, Any], filter_node: Dict[str, Any]) -> bool:
    """
    递归判断单个文档是否符合某个过滤节点（规则或条件组）的条件。
    :param doc: 待判断的文档字典
    :param filter_node: 过滤节点，可以是规则(Rule)或条件组(ConditionGroup)
    :return: 是否符合条件 (True/False)
    """
    # 1. 判断当前节点是“条件组”还是“规则”
    # 条件组的特点：有 "logic" 和 "rules" 键
    if "logic" in filter_node and "rules" in filter_node:
        # 这是一个条件组，进行递归判断
        logic = filter_node.get("logic", "AND").upper()
        sub_rules = filter_node.get("rules", [])

        sub_results = []
        for condition in sub_rules:
            try:
                sub_results.append(_evaluate_doc_against_filter(doc, condition))
            except Exception as e:
                # 递归过程中遇到错误，视为该子条件不满足
                logger.error(f"递归判断子条件时出错: {str(e)}", exc_info=True)
                sub_results.append(False)

        # 根据逻辑符组合结果
        if logic == "AND":
            return all(sub_results)
        elif logic == "OR":
            return any(sub_results)
        else:
            raise ValueError(f"不支持的逻辑符: {logic}")

    # 2. 否则，当前节点是一个“规则”
    else:
        # 这是一个规则，执行字段比较
        field = filter_node.get("field")
        operator = filter_node.get("operator")
        value = filter_node.get("value")

        if field is None or operator is None:
            # 如果规则缺少关键字段，视为无效规则，直接返回False或根据需求处理
            logger.warning(f"过滤规则缺少关键字段 (field 或 operator): {filter_node}")
            return False

        # 文档无目标字段则判定为不满足
        if field not in doc:
            return False

        # 获取文档字段值并执行比较
        doc_value = doc[field]
        op_func = OPERATOR_MAP.get(operator)
        if not op_func:
            raise ValueError(f"不支持的操作符: {operator}")

        return op_func(doc_value, value)

# --- 修改主函数 ---
def execute_filter(
        input_docs: List[Dict[str, Any]],
        filter_config: Dict[str, Any]
) -> Dict[str, List[Dict[str, Any]]]:
    """
    通用过滤核心执行函数 (支持嵌套逻辑)
    :param input_docs: 待过滤的文档列表
    :param filter_config: 过滤规则配置 (支持嵌套)
    :return: 包含过滤后/未过滤文档列表的字典
    """
    logger.info("=== [generic_filter] 开始执行过滤 (支持嵌套) ===")
    logger.info(f"待过滤文档数量: {len(input_docs)}")
    # 使用 json.dumps 美化输出，便于日志阅读
    logger.info(f"过滤规则配置: {json.dumps(filter_config, indent=2, ensure_ascii=False)}")

    filtered_docs = []
    unfiltered_docs = []

    for doc in input_docs:
        try:
            # 对每个文档，从整个 filter_config 根节点开始进行递归判断
            is_match = _evaluate_doc_against_filter(doc, filter_config)

            if is_match:
                filtered_docs.append(doc)
            else:
                unfiltered_docs.append(doc)

        except Exception as e:
            logger.error(f"处理文档 {doc.get('doc_id', '未知ID')} 时出错: {str(e)}", exc_info=True)
            unfiltered_docs.append(doc)

    logger.info(f"过滤完成 - 符合条件: {len(filtered_docs)} 条, 不符合条件: {len(unfiltered_docs)} 条")

    return {
        "filtered_docs": json.dumps(filtered_docs, ensure_ascii=False, indent=2),
        "unfiltered_docs": json.dumps(unfiltered_docs, ensure_ascii=False, indent=2)
    }