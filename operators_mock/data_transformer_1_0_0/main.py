# -*- coding: utf-8 -*-

import json
import xml.etree.ElementTree as ET
from typing import Any, Dict

from log import logger
from response import ResponseCode, ResponseMessage, ResMsg
from core import (
    LLM_TRANSFORM_TYPE,
    LLMServiceError,
    SUPPORTED_TRANSFORM_TYPES,
    llm_transform,
    transform,
)


def _parse_transform_config(transform_config_raw: Any) -> Dict[str, Any]:
    if transform_config_raw is None:
        return {}
    if isinstance(transform_config_raw, dict):
        return transform_config_raw

    text = str(transform_config_raw).strip()
    if not text:
        return {}

    try:
        return json.loads(text)
    except json.JSONDecodeError:
        return {}


def _validate_llm_service(llm_service_raw: Any) -> Dict[str, str]:
    if not isinstance(llm_service_raw, dict):
        raise ValueError("llm_service must be an object")

    base_url = str(llm_service_raw.get("base_url") or "").strip()
    api_key = str(llm_service_raw.get("api_key") or "").strip()
    model_name = str(llm_service_raw.get("model_name") or llm_service_raw.get("model") or "").strip()

    if not base_url:
        raise ValueError("llm_service.base_url is required")
    if not api_key:
        raise ValueError("llm_service.api_key is required")
    if not model_name:
        raise ValueError("llm_service.model_name is required")

    return {"base_url": base_url, "api_key": api_key, "model_name": model_name}


def run(inputs: Dict[str, Any]) -> Dict[str, Any]:
    resp = ResMsg()

    try:
        input_data = inputs.get("input_data")
        if input_data is None:
            resp.update(
                code=ResponseCode.PARAM_FAIL,
                msg=f"{ResponseMessage.PARAM_FAIL}: input_data is required",
                data={},
            )
            return resp.data
        input_data = str(input_data)

        transform_type_raw = inputs.get("transform_type")
        transform_type = str(transform_type_raw).strip() if transform_type_raw is not None else ""
        config = _parse_transform_config(inputs.get("transform_config"))
        custom_prompt = str(inputs.get("custom_prompt") or "").strip()

        use_llm = (
            not transform_type
            or transform_type == LLM_TRANSFORM_TYPE
            or transform_type not in SUPPORTED_TRANSFORM_TYPES
        )

        if use_llm:
            llm_service = _validate_llm_service(inputs.get("llm_service"))

            if not transform_type:
                route_reason = "empty_transform_type"
            elif transform_type == LLM_TRANSFORM_TYPE:
                route_reason = "explicit_llm_transform"
            else:
                route_reason = "invalid_transform_type_fallback"

            logger.info(
                "data_transformer start, route=llm, "
                f"reason={route_reason}, transform_type={transform_type or '<empty>'}, input_len={len(input_data)}"
            )
            output_data = llm_transform(
                input_data=input_data,
                custom_prompt=custom_prompt,
                llm_service=llm_service,
                config=config,
            )
        else:
            logger.info(
                f"data_transformer start, route=builtin, transform_type={transform_type}, input_len={len(input_data)}"
            )
            output_data = transform(input_data, transform_type, config)

        resp.update(
            code=ResponseCode.SUCCESS,
            msg=ResponseMessage.SUCCESS,
            data={"output_data": output_data},
        )
        return resp.data

    except (ValueError, json.JSONDecodeError) as exc:
        logger.exception("data_transformer transform failed")
        message_prefix = ResponseMessage.PARAM_FAIL if "llm_service" in str(exc) else ResponseMessage.BUSINESS_FAIL
        code = ResponseCode.PARAM_FAIL if "llm_service" in str(exc) else ResponseCode.BUSINESS_FAIL
        resp.update(code=code, msg=f"{message_prefix}: {exc}", data={})
        return resp.data

    except LLMServiceError as exc:
        logger.exception("data_transformer llm transform failed")
        resp.update(code=ResponseCode.BUSINESS_FAIL, msg=f"{ResponseMessage.BUSINESS_FAIL}: {exc}", data={})
        return resp.data

    except ET.ParseError:
        logger.exception("data_transformer xml parse failed")
        resp.update(
            code=ResponseCode.BUSINESS_FAIL,
            msg=f"{ResponseMessage.BUSINESS_FAIL}: XML parse failed",
            data={},
        )
        return resp.data

    except Exception as exc:
        logger.exception("data_transformer unexpected error")
        resp.update(code=ResponseCode.BUSINESS_FAIL, msg=f"{ResponseMessage.BUSINESS_FAIL}: {exc}", data={})
        return resp.data


if __name__ == "__main__":
    test_cases = [
        {
            "desc": "str_to_json",
            "inputs": {
                "input_data": '{"a":1,"b":"中文"}',
                "transform_type": "str_to_json",
                "transform_config": '{"indent": 2, "ensure_ascii": false}',
            },
        },
        {
            "desc": "fallback_invalid_type_without_llm_service",
            "inputs": {
                "input_data": "hello",
                "transform_type": "unknown_xxx",
                "custom_prompt": "将输入转成项目符号列表，每行一个词。",
            },
        },
        {
            "desc": "llm_transform_with_llm_service",
            "inputs": {
                "input_data": "会议结论：本周完成接口联调，下周开始回归测试，并补充监控告警。",
                "transform_type": "llm_transform",
                "custom_prompt": "将输入整理成三条编号要点，每条一句话，表达简洁正式。",
                "transform_config": '{"llm_timeout_seconds": 30}',
                "llm_service": {
                    "base_url": "https://api.siliconflow.cn/v1/chat/completions",
                    "api_key": "sk-piejpyvjrgkgqvfyggniqrfvdgicejhubzqxqhfezopbdyxm",
                    "model_name": "Qwen/Qwen3-14B",
                },
            },
        },
    ]

    for case in test_cases:
        print(f"\n[{case['desc']}]")
        print(json.dumps(run(case["inputs"]), ensure_ascii=False, indent=2))
