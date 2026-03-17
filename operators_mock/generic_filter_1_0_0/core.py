# -*- coding: utf-8 -*-

from typing import Dict, List, Any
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


def execute_filter(
        input_docs: List[Dict[str, Any]],
        filter_config: Dict[str, Any]
) -> Dict[str, List[Dict[str, Any]]]:
    """
    通用过滤核心执行函数
    :param input_docs: 待过滤的文档列表
    :param filter_config: 过滤规则配置
    :return: 包含过滤后/未过滤文档列表的字典
    """
    logger.info("=== [generic_filter] 开始执行过滤 ===")
    logger.info(f"待过滤文档数量: {len(input_docs)}")
    logger.info(f"过滤规则配置: {filter_config}")

    filtered_docs = []
    unfiltered_docs = []

    # 解析过滤规则
    logic = filter_config.get("logic", "AND").upper()
    rules = filter_config.get("rules", [])

    for doc in input_docs:
        try:
            # 逐个校验规则
            rule_results = []
            for rule in rules:
                field = rule.get("field")
                operator = rule.get("operator")
                value = rule.get("value")

                # 文档无目标字段则判定为不满足
                if field not in doc:
                    rule_results.append(False)
                    continue

                # 获取文档字段值并执行比较
                doc_value = doc[field]
                op_func = OPERATOR_MAP.get(operator)
                if not op_func:
                    raise ValueError(f"不支持的操作符: {operator}")

                rule_results.append(op_func(doc_value, value))

            # 根据逻辑符（AND/OR）判断文档是否满足过滤条件
            if logic == "AND":
                is_match = all(rule_results)
            elif logic == "OR":
                is_match = any(rule_results)
            else:
                raise ValueError(f"不支持的逻辑符: {logic}")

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