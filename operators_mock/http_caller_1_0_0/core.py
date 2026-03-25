"""http_caller 核心请求逻辑。"""

import json
import time
from typing import Any, Dict, Tuple

import requests


ALLOWED_METHODS = {"GET", "POST", "PUT", "PATCH", "DELETE"}
ALLOWED_BODY_TYPES = {"json", "raw", "form_urlencoded"}


class ParamValidationError(ValueError):
    """输入参数不合法时抛出。"""


class HttpRequestError(Exception):
    """HTTP 请求异常或目标接口返回非 2xx 时抛出。"""

    def __init__(self, reason: str, data: Dict[str, Any]):
        super().__init__(reason)
        self.data = data


def default_response_data(url: str = "", error_message: str = "") -> Dict[str, Any]:
    """构造默认输出结构。"""
    return {
        "status": 0,
        "response": "",
        "total_time": 0.0,
        "response_size": 0,
        "response_headers": "{}",
        "final_url": url,
        "error_message": error_message,
    }


def _build_body(body: str, body_type: str) -> Tuple[Dict[str, Any], str]:
    """根据请求体类型构造 ``requests`` 调用参数。"""
    if not body:
        return {}, ""

    if body_type == "json":
        return {"json": json.loads(body)}, "application/json"

    if body_type == "form_urlencoded":
        parsed = json.loads(body)
        form_data = {str(key): "" if value is None else str(value) for key, value in parsed.items()}
        return {"data": form_data}, "application/x-www-form-urlencoded"

    return {"data": body}, ""


def _build_response_data(response: requests.Response, elapsed_seconds: float, error_message: str = "") -> Dict[str, Any]:
    """将 ``requests.Response`` 转换为算子输出结构。"""
    return {
        "status": response.status_code,
        "response": response.text,
        "total_time": round(elapsed_seconds, 6),
        "response_size": len(response.content),
        "response_headers": json.dumps(dict(response.headers), ensure_ascii=False),
        "final_url": response.url,
        "error_message": error_message,
    }


def http_request(
    url: str,
    method: str,
    query_params: Dict[str, Any],
    headers: Dict[str, str],
    body: str,
    body_type: str,
    timeout_seconds: int,
) -> Dict[str, Any]:
    """执行同步 HTTP 请求。"""
    request_headers = dict(headers)
    body_kwargs, content_type = _build_body(body or "", body_type)
    if content_type:
        request_headers.setdefault("Content-Type", content_type)

    start_time = time.perf_counter()
    try:
        response = requests.request(
            method=method,
            url=url,
            params=query_params,
            headers=request_headers,
            timeout=timeout_seconds,
            **body_kwargs,
        )
    except requests.RequestException as exc:
        elapsed_seconds = time.perf_counter() - start_time
        error_message = str(exc) or exc.__class__.__name__
        data = default_response_data(url, error_message=error_message)
        data["total_time"] = round(elapsed_seconds, 6)
        raise HttpRequestError(error_message, data) from exc

    elapsed_seconds = time.perf_counter() - start_time
    if response.ok:
        return _build_response_data(response, elapsed_seconds)

    error_message = f"HTTP {response.status_code} {response.reason}".strip()
    raise HttpRequestError(error_message, _build_response_data(response, elapsed_seconds, error_message=error_message))
