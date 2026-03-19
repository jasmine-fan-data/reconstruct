# -*- coding: utf-8 -*-
"""
generic_filter 算子入口

对 JSON 对象数组执行条件过滤，使用条件列表和布尔表达式组合筛选规则。
"""

import json
from typing import Any, Dict

from log import logger
from response import ResMsg, ResponseCode, ResponseMessage
from core import parse_input_docs, validate_filter_config, execute_filter


def run(inputs: Dict[str, Any]) -> Dict[str, Any]:
    """算子执行入口。

    Args:
        inputs: 包含 ``input_docs`` 和 ``filter_config`` 的输入字典。

    Returns:
        标准响应结构 ``{code, msg, data}``，不会向外部抛出异常。
    """
    resp = ResMsg()
    try:
        if not isinstance(inputs, dict):
            resp.update(code=ResponseCode.PARAM_FAIL, msg="inputs 必须为对象", data={})
            return resp.data

        input_docs = parse_input_docs(inputs.get("input_docs"))
        conditions, expression_ast = validate_filter_config(inputs.get("filter_config"))
        result = execute_filter(input_docs, conditions, expression_ast)

        resp.update(code=ResponseCode.SUCCESS, msg=ResponseMessage.SUCCESS, data=result)
        return resp.data
    except ValueError as exc:
        logger.warning(f"参数校验失败: {exc}")
        resp.update(code=ResponseCode.PARAM_FAIL, msg=f"{ResponseMessage.PARAM_FAIL}: {exc}", data={})
        return resp.data
    except Exception as exc:
        logger.exception("run() 内发生业务异常")
        resp.update(code=ResponseCode.BUSINESS_FAIL, msg=f"{ResponseMessage.BUSINESS_FAIL}: {exc}", data={})
        return resp.data


if __name__ == "__main__":
    demo_cases = [
        {
            "name": "basic_and_expression",
            "inputs": {
                "input_docs": "[{\"doc_id\":\"doc_1\",\"category\":\"finance\",\"word_count\":1500},{\"doc_id\":\"doc_2\",\"category\":\"weather\",\"word_count\":300},{\"doc_id\":\"doc_3\",\"category\":\"finance\",\"word_count\":800}]",
                "filter_config": {
                    "conditions": [
                        {
                            "condition_id": "c1",
                            "field": "category",
                            "operator": "==",
                            "value_type": "string",
                            "value": "finance",
                        },
                        {
                            "condition_id": "c2",
                            "field": "word_count",
                            "operator": ">=",
                            "value_type": "integer",
                            "value": "500",
                        },
                    ],
                    "expression": "c1 AND c2",
                },
            },
        },
        {
            "name": "nested_path_with_not",
            "inputs": {
                "input_docs": "[{\"doc_id\":\"doc_1\",\"metadata\":{\"score\":0.92}},{\"doc_id\":\"doc_2\",\"metadata\":{\"score\":0.65}},{\"doc_id\":\"doc_3\"}]",
                "filter_config": {
                    "conditions": [
                        {
                            "condition_id": "c1",
                            "field": "metadata.score",
                            "operator": ">=",
                            "value_type": "float",
                            "value": "0.8",
                        },
                        {
                            "condition_id": "c2",
                            "field": "metadata.score",
                            "operator": "exists",
                            "value_type": "string",
                            "value": "",
                        },
                    ],
                    "expression": "c1 OR NOT c2",
                },
            },
        },
        {
            "name": "complex_grouped_expression",
            "inputs": {
                "input_docs": "[{\"doc_id\":\"doc_1\",\"category\":\"finance\",\"word_count\":1500,\"metadata\":{\"score\":0.92},\"status\":\"active\"},{\"doc_id\":\"doc_2\",\"category\":\"finance\",\"word_count\":400,\"metadata\":{\"score\":0.85},\"status\":\"archived\"},{\"doc_id\":\"doc_3\",\"category\":\"weather\",\"word_count\":900,\"metadata\":{\"score\":0.88},\"status\":\"active\"},{\"doc_id\":\"doc_4\",\"category\":\"finance\",\"word_count\":700,\"status\":\"active\"}]",
                "filter_config": {
                    "conditions": [
                        {
                            "condition_id": "c1",
                            "field": "category",
                            "operator": "==",
                            "value_type": "string",
                            "value": "finance",
                        },
                        {
                            "condition_id": "c2",
                            "field": "word_count",
                            "operator": ">=",
                            "value_type": "integer",
                            "value": "500",
                        },
                        {
                            "condition_id": "c3",
                            "field": "metadata.score",
                            "operator": ">=",
                            "value_type": "float",
                            "value": "0.9",
                        },
                        {
                            "condition_id": "c4",
                            "field": "status",
                            "operator": "!=",
                            "value_type": "string",
                            "value": "archived",
                        },
                    ],
                    "expression": "(c1 AND c2) AND (c3 OR c4)",
                },
            },
        },
        {
            "name": "invalid_expression_unknown_condition",
            "inputs": {
                "input_docs": "[{\"doc_id\":\"doc_1\",\"category\":\"finance\"}]",
                "filter_config": {
                    "conditions": [
                        {
                            "condition_id": "c1",
                            "field": "category",
                            "operator": "==",
                            "value_type": "string",
                            "value": "finance",
                        }
                    ],
                    "expression": "c1 AND c2",
                },
            },
        },
    ]

    for case in demo_cases:
        logger.info(f"\n=== demo: {case['name']} ===")
        logger.info(json.dumps(run(case["inputs"]), ensure_ascii=False, indent=2))
