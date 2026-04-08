# -*- coding: utf-8 -*-

from __future__ import annotations

import json
from typing import Any

from core import merge_data
from log import logger
from response import DataMergerError, ParamValidationError, ResponseCode, ResponseMessage, ResMsg


SUPPORTED_MERGE_STRATEGIES = {"concat", "union", "intersect"}
SUPPORTED_DEDUP_KEEP = {"first", "last", "highest_score"}
SUPPORTED_SORT_ORDER = {"asc", "desc"}


def _validate_boolean(value: Any, param_name: str, default: bool) -> bool:
    if value is None:
        return default
    if not isinstance(value, bool):
        raise ParamValidationError(ResponseMessage.PARAM_FAIL, param_name=param_name, detail="必须是布尔类型")
    return value


def _validate_non_negative_integer(value: Any, param_name: str, default: int) -> int:
    if value is None:
        return default
    if isinstance(value, bool) or not isinstance(value, int) or value < 0:
        raise ParamValidationError(ResponseMessage.PARAM_FAIL, param_name=param_name, detail="必须是大于等于 0 的整数")
    return value


def _validate_string(value: Any, param_name: str, required: bool = False, default: str = "") -> str:
    if value is None:
        value = default
    if not isinstance(value, str):
        raise ParamValidationError(ResponseMessage.PARAM_FAIL, param_name=param_name, detail="必须是字符串类型")
    normalized = value.strip()
    if required and not normalized:
        raise ParamValidationError(ResponseMessage.PARAM_FAIL, param_name=param_name, detail="不能为空")
    return normalized


def _validate_float(value: Any, param_name: str, default: float = 0.0) -> float:
    if value is None or value == "":
        return default
    if isinstance(value, bool):
        raise ParamValidationError(ResponseMessage.PARAM_FAIL, param_name=param_name, detail="必须是数值类型")
    if isinstance(value, (int, float)):
        return float(value)
    raise ParamValidationError(ResponseMessage.PARAM_FAIL, param_name=param_name, detail="必须是数值类型")


def _validate_named_object_list(
    value: Any,
    param_name: str,
    required_keys: tuple[str, ...],
) -> list[dict[str, str]]:
    if value is None:
        return []
    if not isinstance(value, list):
        raise ParamValidationError(ResponseMessage.PARAM_FAIL, param_name=param_name, detail="必须是对象数组")

    normalized_items = []
    for index, item in enumerate(value):
        if not isinstance(item, dict):
            raise ParamValidationError(
                ResponseMessage.PARAM_FAIL,
                param_name=f"{param_name}[{index}]",
                detail="必须是对象类型",
            )
        normalized_item: dict[str, str] = {}
        for key in required_keys:
            normalized_item[key] = _validate_string(item.get(key), f"{param_name}[{index}].{key}", required=True)
        normalized_items.append(normalized_item)
    return normalized_items


def _validate_records(value: Any, param_name: str) -> list[dict[str, Any]]:
    if not isinstance(value, list):
        raise ParamValidationError(ResponseMessage.PARAM_FAIL, param_name=param_name, detail="必须是对象数组")

    normalized_records = []
    for index, item in enumerate(value):
        if not isinstance(item, dict):
            raise ParamValidationError(
                ResponseMessage.PARAM_FAIL,
                param_name=f"{param_name}[{index}]",
                detail="必须是对象类型",
            )
        normalized_records.append(
            {
                "id": _validate_string(item.get("id"), f"{param_name}[{index}].id", required=False),
                "relevance": _validate_float(item.get("relevance"), f"{param_name}[{index}].relevance", default=0.0),
                "raw": _validate_string(item.get("raw"), f"{param_name}[{index}].raw", required=True),
            }
        )
    return normalized_records


def _validate_data_sources(value: Any) -> list[dict[str, Any]]:
    if not isinstance(value, list):
        raise ParamValidationError(ResponseMessage.PARAM_FAIL, param_name="data_sources", detail="必须是对象数组")
    if not value:
        raise ParamValidationError(ResponseMessage.PARAM_FAIL, param_name="data_sources", detail="不能为空")

    normalized_sources = []
    seen_source_ids = set()
    for index, item in enumerate(value):
        if not isinstance(item, dict):
            raise ParamValidationError(
                ResponseMessage.PARAM_FAIL,
                param_name=f"data_sources[{index}]",
                detail="必须是对象类型",
            )
        source_id = _validate_string(item.get("source_id"), f"data_sources[{index}].source_id", required=True)
        if source_id in seen_source_ids:
            raise ParamValidationError(
                ResponseMessage.PARAM_FAIL,
                param_name=f"data_sources[{index}].source_id",
                detail="不能重复",
            )
        seen_source_ids.add(source_id)
        normalized_sources.append(
            {
                "source_id": source_id,
                "records": _validate_records(item.get("records"), f"data_sources[{index}].records"),
                "field_mappings": _validate_named_object_list(
                    item.get("field_mappings"),
                    f"data_sources[{index}].field_mappings",
                    required_keys=("source_field", "target_field"),
                ),
                "extra_fields": _validate_named_object_list(
                    item.get("extra_fields"),
                    f"data_sources[{index}].extra_fields",
                    required_keys=("field_name", "field_value"),
                ),
            }
        )
    return normalized_sources


def _validate(inputs: dict[str, Any]) -> dict[str, Any]:
    data_sources = _validate_data_sources(inputs.get("data_sources"))
    merge_strategy = _validate_string(inputs.get("merge_strategy"), "merge_strategy", default="concat")
    dedup_enabled = _validate_boolean(inputs.get("dedup_enabled"), "dedup_enabled", default=False)
    dedup_rules = _validate_named_object_list(inputs.get("dedup_rules"), "dedup_rules", required_keys=("field_name",))
    dedup_keep = _validate_string(inputs.get("dedup_keep"), "dedup_keep", default="first")
    score_field = _validate_string(inputs.get("score_field"), "score_field", default="")
    sort_by = _validate_string(inputs.get("sort_by"), "sort_by", default="")
    sort_order = _validate_string(inputs.get("sort_order"), "sort_order", default="desc")
    max_results = _validate_non_negative_integer(inputs.get("max_results"), "max_results", default=0)

    if merge_strategy not in SUPPORTED_MERGE_STRATEGIES:
        raise ParamValidationError(
            ResponseMessage.PARAM_FAIL,
            param_name="merge_strategy",
            detail=f"仅支持 {sorted(SUPPORTED_MERGE_STRATEGIES)}",
        )
    if dedup_keep not in SUPPORTED_DEDUP_KEEP:
        raise ParamValidationError(
            ResponseMessage.PARAM_FAIL,
            param_name="dedup_keep",
            detail=f"仅支持 {sorted(SUPPORTED_DEDUP_KEEP)}",
        )
    if sort_order not in SUPPORTED_SORT_ORDER:
        raise ParamValidationError(
            ResponseMessage.PARAM_FAIL,
            param_name="sort_order",
            detail=f"仅支持 {sorted(SUPPORTED_SORT_ORDER)}",
        )

    requires_dedup_rules = dedup_enabled or merge_strategy in {"union", "intersect"}
    if requires_dedup_rules and not dedup_rules:
        raise ParamValidationError(ResponseMessage.PARAM_FAIL, param_name="dedup_rules", detail="当前配置下不能为空")
    if requires_dedup_rules and dedup_keep == "highest_score" and not score_field:
        raise ParamValidationError(ResponseMessage.PARAM_FAIL, param_name="score_field", detail="当前配置下不能为空")

    return {
        "data_sources": data_sources,
        "merge_strategy": merge_strategy,
        "dedup_enabled": dedup_enabled,
        "dedup_rules": dedup_rules,
        "dedup_keep": dedup_keep,
        "score_field": score_field,
        "sort_by": sort_by,
        "sort_order": sort_order,
        "max_results": max_results,
    }


def run(inputs: dict[str, Any]) -> dict[str, Any]:
    """算子统一入口函数。"""
    resp = ResMsg(data={})

    try:
        validated_inputs = _validate(inputs)
        logger.info(
            "data_merger 开始执行: source_count=%s, merge_strategy=%s, dedup_enabled=%s, sort_by=%s, max_results=%s",
            len(validated_inputs["data_sources"]),
            validated_inputs["merge_strategy"],
            validated_inputs["dedup_enabled"],
            validated_inputs["sort_by"],
            validated_inputs["max_results"],
        )

        data, partial_source_ids = merge_data(**validated_inputs)
        if partial_source_ids and data["total_count"] > 0:
            msg = f"{ResponseMessage.PARTIAL_SUCCESS}: 数据源解析失败 {', '.join(partial_source_ids)}"
            resp.update(code=ResponseCode.PARTIAL_SUCCESS, msg=msg, data=data)
            return resp.data

        resp.update(code=ResponseCode.SUCCESS, msg=ResponseMessage.SUCCESS, data=data)
        return resp.data

    except ParamValidationError as exc:
        logger.warning("data_merger 参数校验失败: %s", exc)
        resp.update(code=ResponseCode.PARAM_FAIL, msg=f"{ResponseMessage.PARAM_FAIL}: {exc}", data={})
        return resp.data

    except DataMergerError as exc:
        logger.error("data_merger 业务处理失败: %s", exc)
        resp.update(code=exc.code, msg=f"{ResponseMessage.BUSINESS_FAIL}: {exc}", data={})
        return resp.data

    except Exception as exc:
        logger.exception("data_merger 发生未知异常")
        resp.update(code=ResponseCode.BUSINESS_FAIL, msg=f"{ResponseMessage.BUSINESS_FAIL}: {exc}", data={})
        return resp.data


if __name__ == "__main__":
    demo_cases = [
        {
            "case_name": "多表映射拼接",
            "inputs": {
                "data_sources": [
                    {
                        "source_id": "knowledge_base_qa",
                        "records": [
                            {
                                "id": "doc_001",
                                "relevance": 0.92,
                                "raw": json.dumps(
                                    {
                                        "doc_title": "信用卡申请流程",
                                        "content": "信用卡申请需要提交身份证、收入证明等材料...",
                                        "score": 0.92,
                                        "content_no": "doc_001",
                                    },
                                    ensure_ascii=False,
                                ),
                            }
                        ],
                        "field_mappings": [
                            {"source_field": "doc_title", "target_field": "title"},
                            {"source_field": "content", "target_field": "text"},
                            {"source_field": "score", "target_field": "relevance_score"},
                            {"source_field": "content_no", "target_field": "doc_id"},
                        ],
                        "extra_fields": [
                            {"field_name": "source_table", "field_value": "knowledge_base_qa"},
                        ],
                    },
                    {
                        "source_id": "faq_index",
                        "records": [
                            {
                                "id": "faq_101",
                                "relevance": 0.88,
                                "raw": json.dumps(
                                    {
                                        "question": "如何申请信用卡？",
                                        "answer": "您可以通过手机银行、网银或柜台申请信用卡...",
                                        "rank": 0.88,
                                        "faq_id": "faq_101",
                                    },
                                    ensure_ascii=False,
                                ),
                            }
                        ],
                        "field_mappings": [
                            {"source_field": "question", "target_field": "title"},
                            {"source_field": "answer", "target_field": "text"},
                            {"source_field": "rank", "target_field": "relevance_score"},
                            {"source_field": "faq_id", "target_field": "doc_id"},
                        ],
                        "extra_fields": [
                            {"field_name": "source_table", "field_value": "faq_index"},
                        ],
                    },
                ],
                "merge_strategy": "concat",
                "sort_by": "relevance_score",
                "sort_order": "desc",
            },
        },
        {
            "case_name": "按 doc_id 去重保留高分",
            "inputs": {
                "data_sources": [
                    {
                        "source_id": "vector_search",
                        "records": [
                            {
                                "id": "doc_001",
                                "relevance": 0.86,
                                "raw": json.dumps(
                                    {
                                        "doc_id": "doc_001",
                                        "title": "信用卡冻结解除",
                                        "relevance_score": 0.86,
                                    },
                                    ensure_ascii=False,
                                ),
                            }
                        ],
                        "field_mappings": [],
                        "extra_fields": [],
                    },
                    {
                        "source_id": "fulltext_search",
                        "records": [
                            {
                                "id": "doc_001",
                                "relevance": 0.91,
                                "raw": json.dumps(
                                    {
                                        "doc_id": "doc_001",
                                        "title": "信用卡冻结解除",
                                        "relevance_score": 0.91,
                                    },
                                    ensure_ascii=False,
                                ),
                            }
                        ],
                        "field_mappings": [],
                        "extra_fields": [],
                    },
                ],
                "merge_strategy": "union",
                "dedup_rules": [{"field_name": "doc_id"}],
                "dedup_keep": "highest_score",
                "score_field": "relevance_score",
            },
        },
    ]

    for case in demo_cases:
        print(f"\n===== {case['case_name']} =====")
        print(json.dumps(run(case["inputs"]), ensure_ascii=False, indent=2))
