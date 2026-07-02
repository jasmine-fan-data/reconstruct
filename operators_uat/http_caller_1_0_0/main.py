# -*- coding: utf-8 -*-
"""http_caller 算子入口。

负责输入参数校验、默认值归一化，以及统一响应结构封装。
核心 HTTP 调用逻辑下沉到 ``core.py``，入口层不直接处理请求细节。
"""

import json
from typing import Any, Dict

from core import ALLOWED_BODY_TYPES, ALLOWED_METHODS, HttpRequestError, ParamValidationError, default_response_data, http_request
from log import logger
from response import ResMsg, ResponseCode, ResponseMessage


def _build_message(base_message: str, detail: str = "") -> str:
    """拼接统一错误消息。"""
    detail = (detail or "").strip()
    return f"{base_message}: {detail}" if detail else base_message


def _parse_json_object(raw_value: Any, field_name: str) -> Dict[str, Any]:
    """将 JSON 对象字符串解析为字典。"""
    if raw_value in (None, ""):
        return {}
    if not isinstance(raw_value, str):
        raise ParamValidationError(f"{field_name} 必须是 JSON 对象字符串")

    try:
        parsed = json.loads(raw_value)
    except json.JSONDecodeError as exc:
        raise ParamValidationError(f"{field_name} 不是合法 JSON: {exc.msg}") from exc

    if not isinstance(parsed, dict):
        raise ParamValidationError(f"{field_name} 必须是 JSON 对象字符串")
    return parsed


def _normalize_headers(headers: Dict[str, Any]) -> Dict[str, str]:
    """将请求头统一转换为字符串键值。"""
    normalized: Dict[str, str] = {}
    for key, value in headers.items():
        normalized[str(key)] = "" if value is None else str(value)
    return normalized


def _validate_timeout_seconds(value: Any) -> int:
    """校验超时时间，并转换为整数秒。"""
    try:
        timeout_seconds = int(value)
    except (TypeError, ValueError):
        raise ParamValidationError("timeout_seconds 必须是 1 到 300 之间的整数")

    if not (1 <= timeout_seconds <= 300):
        raise ParamValidationError("timeout_seconds 必须是 1 到 300 之间的整数")
    return timeout_seconds


def validate_inputs(inputs: Dict[str, Any]) -> Dict[str, Any]:
    """校验并规范化算子输入参数"""
    if not isinstance(inputs, dict):
        raise ParamValidationError("inputs 必须是对象")

    url = str(inputs.get("url") or "").strip()
    if not url:
        raise ParamValidationError("url 不能为空")

    method = str(inputs.get("method") or "POST").upper()
    if method not in ALLOWED_METHODS:
        raise ParamValidationError(f"不支持的 method: {method}")

    body_type = str(inputs.get("body_type") or "json").lower()
    if body_type not in ALLOWED_BODY_TYPES:
        raise ParamValidationError(f"不支持的 body_type: {body_type}")

    query_params = _parse_json_object(inputs.get("query_params", "{}"), "query_params")
    headers = _normalize_headers(_parse_json_object(inputs.get("headers", "{}"), "headers"))

    raw_body = inputs.get("body", "")
    body = "" if raw_body is None else str(raw_body)
    if body:
        if body_type == "json":
            try:
                json.loads(body)
            except json.JSONDecodeError as exc:
                raise ParamValidationError(f"body 不是合法 JSON: {exc.msg}") from exc
        elif body_type == "form_urlencoded":
            _parse_json_object(body, "body")

    timeout_seconds = _validate_timeout_seconds(inputs.get("timeout_seconds", 30))

    return {
        "url": url,
        "method": method,
        "query_params": query_params,
        "headers": headers,
        "body": body,
        "body_type": body_type,
        "timeout_seconds": timeout_seconds,
    }


def run(inputs: Dict[str, Any]) -> Dict[str, Any]:
    """HTTP 调用算子统一入口。"""
    resp = ResMsg(data={})
    raw_url = str(inputs.get("url") or "").strip() if isinstance(inputs, dict) else ""

    try:
        validated_inputs = validate_inputs(inputs)
        result = http_request(**validated_inputs)
        resp.update(code=ResponseCode.SUCCESS, msg=ResponseMessage.SUCCESS, data=result)
        return resp.data
    except ParamValidationError as exc:
        logger.warning(f"http_caller 参数校验失败: {exc}")
        resp.update(
            code=ResponseCode.PARAM_FAIL,
            msg=_build_message(ResponseMessage.PARAM_FAIL, str(exc)),
            data=default_response_data(raw_url, error_message=str(exc)),
        )
        return resp.data
    except HttpRequestError as exc:
        logger.warning(f"http_caller 请求失败: {exc}")
        resp.update(
            code=ResponseCode.BUSINESS_FAIL,
            msg=_build_message(ResponseMessage.BUSINESS_FAIL, str(exc)),
            data=exc.data,
        )
        return resp.data
    except Exception as exc:
        logger.exception("http_caller 执行异常")
        resp.update(
            code=ResponseCode.BUSINESS_FAIL,
            msg=_build_message(ResponseMessage.BUSINESS_FAIL, str(exc)),
            data=default_response_data(raw_url, error_message=str(exc)),
        )
        return resp.data


if __name__ == "__main__":
    # 基于最新设计的最小可运行示例与用例补充
    demo_cases = [
    #     {
    #         # 用例1：POST JSON 请求（默认 body_type=json），应返回 200 且 data 包含 response_headers/final_url 等字段
    #         "name": "post_json_success",
    #         "inputs": {
    #             "url": "https://httpbin.org/post",
    #             "method": "POST",
    #             "headers": "{\"User-Agent\": \"znwd-engine/http_caller\"}",
    #             "query_params": "{\"source\": \"demo\"}",
    #             "body": "{\"name\": \"test\", \"value\": 123}"
    #         },
    #     },
        {
            # 用例2：POST + Authorization 请求头 + 原始文本 body
            "name": "post_with_auth",
            "inputs": {
                "url": "http://msmpllm.spdb.com:8080/09t2ly/v1/chat/completions",
                "method": "POST",
                "query_params": "",
                "headers": "{\"Authorization\": \"o4ncynog7j74gl91az6gu5w0jwv5vqca\", \"Content-Type\": \"application/json\"}",
                "body": "{\"model\": \"qwen\", \"messages\": [{\"role\": \"system\", \"content\": \"角色：专业、严谨的浦发银行知识专家。\"}, {\"role\": \"user\", \"content\": \"如何申请浦闪贷\"}], \"stream\": false, \"temperature\": 0.1, \"top_p\": 1.0}",
                "body_type": "raw",
                "timeout_seconds": 10
            },
        },
        {
            # 用例3（增量）：无效 headers JSON，期望顶层 code=400 且 data 仍符合输出 schema
            "name": "invalid_headers_json_param_fail",
            "inputs": {
                "url": "http://10.144.48.55:8080/4a0raz/v1/chat/completions",
                "method": "POST",
                "headers": "{bad json}",
                "query_params": "{}"
            },
        },
    ]

    for case in demo_cases:
        print(f"\n=== Run demo case: {case['name']} ===")
        resp = run(case["inputs"])
        print(json.dumps(resp, ensure_ascii=False, indent=2))
