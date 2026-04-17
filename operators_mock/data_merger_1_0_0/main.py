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
SUPPORTED_RECORD_FIELDS = {
    "retriever_from",
    "content_no",
    "content",
    "score",
    "metadata.doc_id",
    "metadata.name",
    "metadata.corpus",
}
FIELD_MAPPING_TARGETS = ("content_no", "content", "doc_id", "name", "corpus")


def _validate_boolean(value: Any, param_name: str, default: bool) -> bool:
    """校验布尔参数。"""
    if value is None:
        return default
    if not isinstance(value, bool):
        raise ParamValidationError(ResponseMessage.PARAM_FAIL, param_name=param_name, detail="必须是布尔类型")
    return value


def _validate_non_negative_integer(value: Any, param_name: str, default: int) -> int:
    """校验非负整数。"""
    if value is None:
        return default
    if isinstance(value, bool) or not isinstance(value, int) or value < 0:
        raise ParamValidationError(ResponseMessage.PARAM_FAIL, param_name=param_name, detail="必须是大于等于 0 的整数")
    return value


def _validate_string(value: Any, param_name: str, required: bool = False, default: str = "") -> str:
    """校验字符串参数。"""
    if value is None:
        value = default
    if not isinstance(value, str):
        raise ParamValidationError(ResponseMessage.PARAM_FAIL, param_name=param_name, detail="必须是字符串类型")
    normalized = value.strip()
    if required and not normalized:
        raise ParamValidationError(ResponseMessage.PARAM_FAIL, param_name=param_name, detail="不能为空")
    return normalized


def _validate_float(value: Any, param_name: str, default: float = 0.0) -> float:
    """校验数值参数。"""
    if value is None or value == "":
        return default
    if isinstance(value, bool):
        raise ParamValidationError(ResponseMessage.PARAM_FAIL, param_name=param_name, detail="必须是数值类型")
    if isinstance(value, (int, float)):
        return float(value)
    raise ParamValidationError(ResponseMessage.PARAM_FAIL, param_name=param_name, detail="必须是数值类型")


def _validate_error_object(value: Any, param_name: str) -> dict[str, Any]:
    """校验上游错误对象。"""
    if value is None:
        return {}
    if not isinstance(value, dict):
        raise ParamValidationError(ResponseMessage.PARAM_FAIL, param_name=param_name, detail="必须是对象类型")
    return value


def _validate_raw_results(value: Any, param_name: str) -> list[dict[str, Any]]:
    """校验 raw_results 数组，每项需包含 id、relevance、raw。"""
    if value is None:
        return []
    if not isinstance(value, list):
        raise ParamValidationError(ResponseMessage.PARAM_FAIL, param_name=param_name, detail="必须是对象数组")

    normalized = []
    for index, item in enumerate(value):
        if not isinstance(item, dict):
            raise ParamValidationError(
                ResponseMessage.PARAM_FAIL,
                param_name=f"{param_name}[{index}]",
                detail="必须是对象类型",
            )
        normalized.append(
            {
                "id": _validate_string(item.get("id"), f"{param_name}[{index}].id", required=False),
                "relevance": _validate_float(item.get("relevance"), f"{param_name}[{index}].relevance", default=0.0),
                "raw": _validate_string(item.get("raw"), f"{param_name}[{index}].raw", required=True),
            }
        )
    return normalized


def _validate_retrieval_results(value: Any) -> list[dict[str, Any]]:
    """校验 retrieval_results，直接透传上游 generic_knowledge_retriever 输出格式。"""
    if not isinstance(value, list):
        raise ParamValidationError(ResponseMessage.PARAM_FAIL, param_name="retrieval_results", detail="必须是对象数组")
    if not value:
        raise ParamValidationError(ResponseMessage.PARAM_FAIL, param_name="retrieval_results", detail="不能为空")

    normalized = []
    seen_index_names: set[str] = set()
    for index, item in enumerate(value):
        if not isinstance(item, dict):
            raise ParamValidationError(
                ResponseMessage.PARAM_FAIL,
                param_name=f"retrieval_results[{index}]",
                detail="必须是对象类型",
            )

        index_name = _validate_string(item.get("index_name"), f"retrieval_results[{index}].index_name", required=True)
        if index_name in seen_index_names:
            raise ParamValidationError(
                ResponseMessage.PARAM_FAIL,
                param_name=f"retrieval_results[{index}].index_name",
                detail="不能重复",
            )
        seen_index_names.add(index_name)

        normalized.append(
            {
                "index_name": index_name,
                "raw_results": _validate_raw_results(
                    item.get("raw_results"), f"retrieval_results[{index}].raw_results"
                ),
                "error": _validate_error_object(item.get("error", {}), f"retrieval_results[{index}].error"),
            }
        )
    return normalized


def _validate_field_mappings(value: Any) -> dict[str, dict[str, str]]:
    """校验 field_mappings，支持按索引声明的可选覆盖映射。"""
    if value is None:
        return {}
    if not isinstance(value, list):
        raise ParamValidationError(ResponseMessage.PARAM_FAIL, param_name="field_mappings", detail="必须是对象数组")

    normalized: dict[str, dict[str, str]] = {}
    for index, item in enumerate(value):
        if not isinstance(item, dict):
            raise ParamValidationError(
                ResponseMessage.PARAM_FAIL,
                param_name=f"field_mappings[{index}]",
                detail="必须是对象类型",
            )

        index_name = _validate_string(item.get("index_name"), f"field_mappings[{index}].index_name", required=True)
        if index_name in normalized:
            raise ParamValidationError(
                ResponseMessage.PARAM_FAIL,
                param_name=f"field_mappings[{index}].index_name",
                detail="不能重复",
            )

        mapping = {"index_name": index_name}
        extra_fields = set(item) - {"index_name", *FIELD_MAPPING_TARGETS}
        if extra_fields:
            raise ParamValidationError(
                ResponseMessage.PARAM_FAIL,
                param_name=f"field_mappings[{index}]",
                detail=f"存在不支持的字段: {', '.join(sorted(extra_fields))}",
            )

        for target_name in FIELD_MAPPING_TARGETS:
            mapping[target_name] = _validate_string(
                item.get(target_name),
                f"field_mappings[{index}].{target_name}",
                required=False,
                default="",
            )

        normalized[index_name] = mapping

    return normalized


def _validate_record_field_name(value: Any, param_name: str, *, required: bool, default: str = "") -> str:
    """校验 candidate_docs 字段引用。"""
    field_name = _validate_string(value, param_name, required=required, default=default)
    if not field_name:
        return field_name
    if field_name not in SUPPORTED_RECORD_FIELDS:
        supported = ", ".join(sorted(SUPPORTED_RECORD_FIELDS))
        raise ParamValidationError(
            ResponseMessage.PARAM_FAIL,
            param_name=param_name,
            detail=f"仅支持 {supported}",
        )
    return field_name


def _validate_dedup_rules(value: Any) -> list[dict[str, str]]:
    """校验去重规则。"""
    if value is None:
        return []
    if not isinstance(value, list):
        raise ParamValidationError(ResponseMessage.PARAM_FAIL, param_name="dedup_rules", detail="必须是对象数组")

    normalized = []
    for index, item in enumerate(value):
        if not isinstance(item, dict):
            raise ParamValidationError(
                ResponseMessage.PARAM_FAIL,
                param_name=f"dedup_rules[{index}]",
                detail="必须是对象类型",
            )
        normalized.append(
            {
                "field_name": _validate_record_field_name(
                    item.get("field_name"),
                    f"dedup_rules[{index}].field_name",
                    required=True,
                ),
            }
        )
    return normalized


def _validate_inputs(inputs: dict[str, Any]) -> dict[str, Any]:
    """对输入参数做完整校验并返回规整后的配置。"""
    retrieval_results = _validate_retrieval_results(inputs.get("retrieval_results"))
    field_mappings = _validate_field_mappings(inputs.get("field_mappings"))
    merge_strategy = _validate_string(inputs.get("merge_strategy"), "merge_strategy", default="concat")
    dedup_enabled = _validate_boolean(inputs.get("dedup_enabled"), "dedup_enabled", default=False)
    dedup_rules = _validate_dedup_rules(inputs.get("dedup_rules"))
    dedup_keep = _validate_string(inputs.get("dedup_keep"), "dedup_keep", default="first")
    score_field = _validate_record_field_name(inputs.get("score_field"), "score_field", required=False, default="score")
    sort_by = _validate_record_field_name(inputs.get("sort_by"), "sort_by", required=False, default="")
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
    if dedup_keep == "highest_score" and not score_field:
        raise ParamValidationError(ResponseMessage.PARAM_FAIL, param_name="score_field", detail="当前配置下不能为空")

    return {
        "retrieval_results": retrieval_results,
        "field_mappings": field_mappings,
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
        validated_inputs = _validate_inputs(inputs)
        logger.info(
            "data_merger 开始执行: source_count=%s, merge_strategy=%s, dedup_enabled=%s, sort_by=%s, max_results=%s",
            len(validated_inputs["retrieval_results"]),
            validated_inputs["merge_strategy"],
            validated_inputs["dedup_enabled"],
            validated_inputs["sort_by"],
            validated_inputs["max_results"],
        )

        data = merge_data(**validated_inputs)
        resp.update(code=ResponseCode.SUCCESS, msg=ResponseMessage.SUCCESS, data=data)
        return resp.data

    except ParamValidationError as exc:
        logger.warning("data_merger 参数校验失败: %s", exc)
        resp.update(code=ResponseCode.PARAM_FAIL, msg=f"{ResponseMessage.PARAM_FAIL}: {exc}", data={})
        return resp.data

    except DataMergerError as exc:
        logger.error("data_merger 业务处理失败: %s", exc)
        resp.update(code=ResponseCode.BUSINESS_FAIL, msg=f"{ResponseMessage.BUSINESS_FAIL}: {exc}", data={})
        return resp.data

    except Exception as exc:
        logger.exception("data_merger 发生未知异常")
        resp.update(code=ResponseCode.BUSINESS_FAIL, msg=f"{ResponseMessage.BUSINESS_FAIL}: {exc}", data={})
        return resp.data


if __name__ == "__main__":
    demo_input = {
        "retrieval_results": [
            {
                "index_name": "knowledge_base_qa",
                "raw_results": [
                    {
                        "id": "chunk_001",
                        "relevance": 0.92,
                        "raw": json.dumps(
                            {
                                "content_no": "chunk_001",
                                "content": "信用卡申请需要提交身份证、收入证明等材料...",
                                "doc_id": "doc_001",
                                "doc_name": "信用卡申请流程.pdf",
                                "corpus": "信用卡申请需要提交身份证、收入证明等材料，审批通过后方可发卡。",
                            },
                            ensure_ascii=False,
                        ),
                    }
                ],
                "error": {},
            },
            {
                "index_name": "faq_index",
                "raw_results": [
                    {
                        "id": "faq_101",
                        "relevance": 0.88,
                        "raw": json.dumps(
                            {
                                "faq_id": "faq_101",
                                "answer": "您可以通过手机银行、网银或柜台申请信用卡...",
                                "faq_doc_id": "faq_doc_101",
                                "faq_name": "信用卡 FAQ",
                                "faq_corpus": "您可以通过手机银行、网银或柜台申请信用卡，提交必要资料后等待审核。",
                            },
                            ensure_ascii=False,
                        ),
                    }
                ],
                "error": {},
            },
        ],
        "field_mappings": [
            {
                "index_name": "knowledge_base_qa",
                "name": "doc_name",
            },
            {
                "index_name": "faq_index",
                "content_no": "faq_id",
                "content": "answer",
                "doc_id": "faq_doc_id",
                "name": "faq_name",
                "corpus": "faq_corpus",
            },
        ],
        "merge_strategy": "concat",
        "sort_by": "score",
        "sort_order": "desc",
    }

    print(json.dumps(run(demo_input), ensure_ascii=False, indent=2))
