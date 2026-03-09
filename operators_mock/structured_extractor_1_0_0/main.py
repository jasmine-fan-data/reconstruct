# -*- coding: utf-8 -*-

from __future__ import annotations

import json
from typing import Any, Dict, List

try:
    from .core import SUPPORTED_EXTRACTION_MODES, SUPPORTED_FIELD_TYPES, extract_structured
    from .log import logger
    from .response import (
        LLMServiceError,
        ParamValidationError,
        ResponseCode,
        ResponseMessage,
        ResMsg,
        ResultParseError,
        StructuredExtractorError,
    )
except Exception:  # pragma: no cover
    from core import SUPPORTED_EXTRACTION_MODES, SUPPORTED_FIELD_TYPES, extract_structured
    from log import logger
    from response import (
        LLMServiceError,
        ParamValidationError,
        ResponseCode,
        ResponseMessage,
        ResMsg,
        ResultParseError,
        StructuredExtractorError,
    )


MAX_CONTENT_LENGTH = 12000


def _validate_schema(schema: Any) -> List[Dict[str, Any]]:
    if not schema:
        raise ParamValidationError(message=ResponseMessage.PARAM_FAIL, param_name="schema", detail="schema 不能为空")
    if not isinstance(schema, list):
        raise ParamValidationError(message=ResponseMessage.PARAM_FAIL, param_name="schema", detail="schema 必须是数组类型")

    cleaned: List[Dict[str, Any]] = []
    for idx, item in enumerate(schema):
        if not isinstance(item, dict):
            raise ParamValidationError(
                message=ResponseMessage.PARAM_FAIL, param_name=f"schema[{idx}]", detail="schema 元素必须是对象类型"
            )
        field_name = str(item.get("field_name") or "").strip()
        field_type = str(item.get("field_type") or "string").strip()
        field_desc = str(item.get("field_desc") or "").strip()
        required = item.get("required", False)

        if not field_name:
            raise ParamValidationError(
                message=ResponseMessage.PARAM_FAIL, param_name=f"schema[{idx}].field_name", detail="field_name 不能为空"
            )
        if field_type not in SUPPORTED_FIELD_TYPES:
            raise ParamValidationError(
                message=ResponseMessage.PARAM_FAIL,
                param_name=f"schema[{idx}].field_type",
                detail=f"field_type 非法（{field_type}），支持: {sorted(SUPPORTED_FIELD_TYPES)}",
            )

        cleaned.append(
            {
                "field_name": field_name,
                "field_type": field_type,
                "field_desc": field_desc,
                "required": required,
            }
        )

    return cleaned


def _validate_llm_service(llm_service: Any) -> Dict[str, Any]:
    if not llm_service:
        raise ParamValidationError(message=ResponseMessage.PARAM_FAIL, param_name="llm_service", detail="llm_service 不能为空")
    if not isinstance(llm_service, dict):
        raise ParamValidationError(message=ResponseMessage.PARAM_FAIL, param_name="llm_service", detail="llm_service 必须是对象类型")

    required_fields = ["base_url", "api_key", "model_name"]
    for f in required_fields:
        if not str(llm_service.get(f) or "").strip():
            raise ParamValidationError(
                message=ResponseMessage.PARAM_FAIL, param_name=f"llm_service.{f}", detail=f"{f} 不能为空"
            )
    return llm_service


def run(inputs: Dict[str, Any]) -> Dict[str, Any]:
    """算子统一入口函数。"""
    resp = ResMsg()

    try:
        content = str(inputs.get("content") or "")
        schema = _validate_schema(inputs.get("schema"))
        extraction_mode = str(inputs.get("extraction_mode") or "strict").strip()
        system_prompt = str(inputs.get("system_prompt") or "")
        llm_service = _validate_llm_service(inputs.get("llm_service"))

        if extraction_mode not in SUPPORTED_EXTRACTION_MODES:
            raise ParamValidationError(
                message=ResponseMessage.PARAM_FAIL,
                param_name="extraction_mode",
                detail=f"extraction_mode 非法（{extraction_mode}），支持: {sorted(SUPPORTED_EXTRACTION_MODES)}",
            )

        if not content.strip():
            raise ParamValidationError(
                message=ResponseMessage.PARAM_FAIL,
                param_name="content",
                detail="content 不能为空",
            )
        if len(content) > MAX_CONTENT_LENGTH:
            raise ParamValidationError(
                message=ResponseMessage.PARAM_FAIL,
                param_name="content",
                detail=f"content 长度超限，当前长度={len(content)}，上限={MAX_CONTENT_LENGTH}",
            )

        logger.info(
            "structured_extractor start, "
            f"content_len={len(content)}, max_content_len={MAX_CONTENT_LENGTH}, "
            f"schema_fields={len(schema)}, mode={extraction_mode}"
        )

        data = extract_structured(
            llm_service=llm_service,
            content=content,
            images=[],
            schema=schema,
            extraction_mode=extraction_mode,
            system_prompt_override=system_prompt,
        )

        resp.update(code=ResponseCode.SUCCESS, msg=ResponseMessage.SUCCESS, data=data)
        return resp.data

    except ParamValidationError as exc:
        logger.warning(f"参数校验失败: {exc}")
        resp.update(code=ResponseCode.PARAM_FAIL, msg=f"{ResponseMessage.PARAM_FAIL}: {exc}", data={})
        return resp.data

    except LLMServiceError as exc:
        logger.error(f"LLM 服务调用失败: {exc}")
        resp.update(code=ResponseCode.LLM_SERVICE_ERROR, msg=f"{ResponseMessage.LLM_SERVICE_ERROR}: {exc}", data={})
        return resp.data

    except ResultParseError as exc:
        logger.error(f"提取结果解析失败: {exc}")
        resp.update(code=ResponseCode.RESULT_PARSE_ERROR, msg=f"{ResponseMessage.RESULT_PARSE_ERROR}: {exc}", data={})
        return resp.data

    except StructuredExtractorError as exc:
        logger.error(f"业务处理失败: {exc}")
        resp.update(code=exc.code, msg=f"{ResponseMessage.BUSINESS_FAIL}: {exc}", data={})
        return resp.data

    except Exception as exc:
        logger.exception("未知异常")
        resp.update(code=ResponseCode.BUSINESS_FAIL, msg=f"{ResponseMessage.BUSINESS_FAIL}: {exc}", data={})
        return resp.data


if __name__ == "__main__":
    demo_inputs = {
        "content": "合同编号：A-2026-001。甲方：上海某某公司；乙方：北京某某公司。签署日期：2026-03-01。金额：123456.78 元。",
        "schema": [
            {"field_name": "contract_no", "field_type": "string", "field_desc": "合同编号", "required": True},
            {"field_name": "party_a", "field_type": "string", "field_desc": "甲方名称", "required": True},
            {"field_name": "party_b", "field_type": "string", "field_desc": "乙方名称", "required": True},
            {"field_name": "sign_date", "field_type": "string", "field_desc": "签署日期", "required": False},
            {"field_name": "amount", "field_type": "float", "field_desc": "合同金额（数字）", "required": False},
        ],
        "extraction_mode": "strict",
        "system_prompt": "",
        "llm_service": {
            "base_url": "https://api.siliconflow.cn/v1/chat/completions",
            "api_key": "sk-piejpyvjrgkgqvfyggniqrfvdgicejhubzqxqhfezopbdyxm",
            "model_name": "Qwen/Qwen3-14B",
        },
    }

    print(json.dumps(run(demo_inputs), ensure_ascii=False, indent=2))

