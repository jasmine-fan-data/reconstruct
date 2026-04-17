# -*- coding: utf-8 -*-

from __future__ import annotations

import json
from typing import Any

from core import generate_citations, SUPPORTED_CITATION_FORMATS, DEFAULT_SIMILARITY_THRESHOLD
from log import logger
from response import (
    CitationGeneratorError,
    ParamValidationError,
    ResponseCode,
    ResponseMessage,
    ResMsg,
)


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


def _validate_float_range(
    value: Any, param_name: str, default: float, min_val: float, max_val: float
) -> float:
    """校验浮点数范围。"""
    if value is None or value == "":
        return default
    if isinstance(value, bool):
        raise ParamValidationError(ResponseMessage.PARAM_FAIL, param_name=param_name, detail="必须是数值类型")
    try:
        num = float(value)
    except (TypeError, ValueError) as exc:
        raise ParamValidationError(
            ResponseMessage.PARAM_FAIL, param_name=param_name, detail="必须是有效的数值类型"
        ) from exc
    if not (min_val <= num <= max_val):
        raise ParamValidationError(
            ResponseMessage.PARAM_FAIL,
            param_name=param_name,
            detail=f"必须在 [{min_val}, {max_val}] 之间",
        )
    return num


def _validate_candidate_docs(value: Any, param_name: str) -> list[dict[str, Any]]:
    """校验候选文档列表。"""
    if value is None:
        return []
    if not isinstance(value, list):
        raise ParamValidationError(ResponseMessage.PARAM_FAIL, param_name=param_name, detail="必须是数组类型")
    normalized = []
    for idx, item in enumerate(value):
        if not isinstance(item, dict):
            raise ParamValidationError(
                ResponseMessage.PARAM_FAIL,
                param_name=f"{param_name}[{idx}]",
                detail="必须是对象类型",
            )
        normalized.append(item)
    return normalized


def _validate_inputs(inputs: dict[str, Any]) -> dict[str, Any]:
    """统一入口参数校验。"""
    if not isinstance(inputs, dict):
        raise ParamValidationError(ResponseMessage.PARAM_FAIL, param_name="inputs", detail="必须是对象类型")

    answer = _validate_string(inputs.get("answer"), "answer", required=True)

    # 兼容上游只传 reference 的情况
    candidate_docs = inputs.get("candidate_docs") or inputs.get("reference") or []
    candidate_docs = _validate_candidate_docs(candidate_docs, "candidate_docs")

    citation_format = _validate_string(
        inputs.get("citation_format"), "citation_format", required=False, default="bracket_number"
    )
    if citation_format not in SUPPORTED_CITATION_FORMATS:
        raise ParamValidationError(
            ResponseMessage.PARAM_FAIL,
            param_name="citation_format",
            detail=f"仅支持 {sorted(SUPPORTED_CITATION_FORMATS)}",
        )

    similarity_threshold = _validate_float_range(
        inputs.get("similarity_threshold"),
        "similarity_threshold",
        default=DEFAULT_SIMILARITY_THRESHOLD,
        min_val=0.0,
        max_val=1.0,
    )

    max_citations_per_sentence = int(
        _validate_float_range(
            inputs.get("max_citations_per_sentence"),
            "max_citations_per_sentence",
            default=2.0,
            min_val=1.0,
            max_val=5.0,
        )
    )

    return {
        "answer": answer,
        "candidate_docs": candidate_docs,
        "citation_format": citation_format,
        "similarity_threshold": similarity_threshold,
        "max_citations_per_sentence": max_citations_per_sentence,
    }


def run(inputs: dict[str, Any]) -> dict[str, Any]:
    """引用溯源算子统一入口函数。"""
    resp = ResMsg(data={})

    try:
        validated_inputs = _validate_inputs(inputs)
        logger.info(
            "citation_generator 开始执行: candidate_docs_count=%s, citation_format=%s, threshold=%s",
            len(validated_inputs["candidate_docs"]),
            validated_inputs["citation_format"],
            validated_inputs["similarity_threshold"],
        )

        data = generate_citations(**validated_inputs)
        resp.update(code=ResponseCode.SUCCESS, msg=ResponseMessage.SUCCESS, data=data)
        return resp.data

    except ParamValidationError as exc:
        logger.warning("citation_generator 参数校验失败: %s", exc)
        resp.update(code=ResponseCode.PARAM_FAIL, msg=f"{ResponseMessage.PARAM_FAIL}: {exc}", data={})
        return resp.data

    except CitationGeneratorError as exc:
        logger.error("citation_generator 业务处理失败: %s", exc)
        resp.update(code=ResponseCode.BUSINESS_FAIL, msg=f"{ResponseMessage.BUSINESS_FAIL}: {exc}", data={})
        return resp.data

    except Exception as exc:
        logger.exception("citation_generator 发生未知异常")
        resp.update(code=ResponseCode.BUSINESS_FAIL, msg=f"{ResponseMessage.BUSINESS_FAIL}: {exc}", data={})
        return resp.data


if __name__ == "__main__":
    demo_input = {
        "answer": "员工每年享有5天带薪年假。年假不可跨年度累计。",
        "candidate_docs": [
            {
                "content_no": "cn-3-1",
                "content": "员工每年享有5天带薪年假，用于休息和调养。",
                "score": 0.95,
                "metadata": {
                    "doc_id": "doc_001",
                    "name": "员工手册2024.pdf",
                },
            },
            {
                "content_no": "cn-5-2",
                "content": "年假不可跨年度累计，需在当年内休完。",
                "score": 0.88,
                "metadata": {
                    "doc_id": "doc_002",
                    "name": "考勤管理制度.pdf",
                },
            },
        ],
        "citation_format": "bracket_number",
    }
    print(json.dumps(run(demo_input), ensure_ascii=False, indent=2))
