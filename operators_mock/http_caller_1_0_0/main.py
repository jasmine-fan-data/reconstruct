import json
from typing import Any, Dict

from core import HttpRequestError, ParamValidationError, default_response_data, http_request
from log import logger
from response import ResponseCode, ResponseMessage


def _build_message(base_message: str, detail: str = "") -> str:
    detail = (detail or "").strip()
    return f"{base_message}: {detail}" if detail else base_message


def run(inputs: Dict[str, Any]) -> Dict[str, Any]:
    """HTTP 调用算子主入口。"""
    url = inputs.get("url", "")
    method = inputs.get("method", "POST")
    query_params = inputs.get("query_params", "{}")
    headers = inputs.get("headers", "{}")
    body = inputs.get("body", "")
    body_type = inputs.get("body_type", "json")
    auth_type = inputs.get("auth_type", "none")
    auth_config = inputs.get("auth_config", {})
    timeout_seconds = inputs.get("timeout_seconds", 30)

    try:
        result = http_request(
            url=url,
            method=method,
            query_params=query_params,
            headers=headers,
            body=body,
            body_type=body_type,
            auth_type=auth_type,
            auth_config=auth_config,
            timeout_seconds=timeout_seconds,
        )
        return {
            "code": ResponseCode.SUCCESS,
            "msg": ResponseMessage.SUCCESS,
            "data": result,
        }
    except ParamValidationError as exc:
        return {
            "code": ResponseCode.PARAM_FAIL,
            "msg": _build_message(ResponseMessage.PARAM_FAIL, str(exc)),
            "data": default_response_data(url, error_message=str(exc)),
        }
    except HttpRequestError as exc:
        return {
            "code": ResponseCode.BUSINESS_FAIL,
            "msg": _build_message(ResponseMessage.BUSINESS_FAIL, str(exc)),
            "data": exc.data,
        }
    except Exception as exc:
        logger.exception("run() 函数执行异常")
        return {
            "code": ResponseCode.BUSINESS_FAIL,
            "msg": _build_message(ResponseMessage.BUSINESS_FAIL, str(exc)),
            "data": default_response_data(url, error_message=str(exc)),
        }


if __name__ == "__main__":
    # 基于最新设计的最小可运行示例与用例补充
    demo_cases = [
        {
            # 用例1：POST JSON 请求（默认 body_type=json），应返回 200 且 data 包含 response_headers/final_url 等字段
            "name": "post_json_success",
            "inputs": {
                "url": "https://httpbin.org/post",
                "method": "POST",
                "headers": "{\"User-Agent\": \"znwd-engine/http_caller\"}",
                "query_params": "{\"source\": \"demo\"}",
                "body": "{\"name\": \"test\", \"value\": 123}"
            },
        },
        {
            # 用例2：GET + Bearer 认证 + 原始文本 body（虽对 GET 无意义，仅用于演示 body_type/raw）
            "name": "get_with_bearer_auth",
            "inputs": {
                "url": "https://httpbin.org/get",
                "method": "GET",
                "query_params": "{\"q\": \"hello\"}",
                "headers": "{}",
                "body": "ignored for GET",
                "body_type": "raw",
                "auth_type": "bearer",
                "auth_config": {
                    "auth_token": "demo-token",
                },
                "timeout_seconds": 10
            },
        },
        {
            # 用例3（增量）：无效 headers JSON，期望顶层 code=400 且 data 仍符合输出 schema
            "name": "invalid_headers_json_param_fail",
            "inputs": {
                "url": "https://httpbin.org/get",
                "method": "GET",
                "headers": "{bad json}",
                "query_params": "{}"
            },
        },
    ]

    for case in demo_cases:
        print(f"\n=== Run demo case: {case['name']} ===")
        resp = run(case["inputs"])
        print(json.dumps(resp, ensure_ascii=False, indent=2))
