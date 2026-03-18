import json
import time
from typing import Any, Dict, Tuple

import requests


ALLOWED_METHODS = {"GET", "POST", "PUT", "PATCH", "DELETE"}
ALLOWED_BODY_TYPES = {"json", "raw", "form_urlencoded"}
ALLOWED_AUTH_TYPES = {"none", "bearer", "basic", "api_key"}
ALLOWED_API_KEY_LOCATIONS = {"header", "query"}


class ParamValidationError(ValueError):
    """Raised when operator input parameters are invalid."""


class HttpRequestError(Exception):
    """Raised when the HTTP call fails or returns a non-2xx status."""

    def __init__(self, reason: str, data: Dict[str, Any]):
        super().__init__(reason)
        self.data = data


def default_response_data(url: str = "", error_message: str = "") -> Dict[str, Any]:
    """Construct a response-data dict with safe defaults matching operator.yml output_params."""
    return {
        "status": 0,
        "result": "",
        "total_time": 0.0,
        "response_size": 0,
        "response_headers": "{}",
        "final_url": url,
        "error_message": error_message,
    }


def _parse_json_object(raw_value: str, field_name: str) -> Dict[str, Any]:
    if not raw_value:
        return {}

    try:
        parsed = json.loads(raw_value)
    except json.JSONDecodeError as exc:
        raise ParamValidationError(f"{field_name} 不是合法 JSON: {exc.msg}") from exc

    if not isinstance(parsed, dict):
        raise ParamValidationError(f"{field_name} 必须是 JSON 对象字符串")

    return parsed


def _normalize_headers(headers: Dict[str, Any]) -> Dict[str, str]:
    normalized: Dict[str, str] = {}
    for key, value in headers.items():
        normalized[str(key)] = "" if value is None else str(value)
    return normalized


def _normalize_auth_config(auth_config: Any) -> Dict[str, Any]:
    if auth_config is None or auth_config == "":
        return {}

    if isinstance(auth_config, str):
        return _parse_json_object(auth_config, "auth_config")

    if not isinstance(auth_config, dict):
        raise ParamValidationError("auth_config 必须是对象")

    return auth_config


def _build_body(body: str, body_type: str) -> Tuple[Dict[str, Any], str]:
    """Build request body kwargs and suggested Content-Type.

    Returns:
        Tuple of (requests_kwargs, content_type). content_type is empty when
        no explicit Content-Type is needed.
    """
    if not body:
        return {}, ""

    if body_type == "json":
        try:
            parsed = json.loads(body)
        except json.JSONDecodeError as exc:
            raise ParamValidationError(f"body 不是合法 JSON: {exc.msg}") from exc
        return {"json": parsed}, "application/json"

    if body_type == "form_urlencoded":
        parsed = _parse_json_object(body, "body")
        form_data = {str(key): "" if value is None else str(value) for key, value in parsed.items()}
        return {"data": form_data}, "application/x-www-form-urlencoded"

    return {"data": body}, ""


def _apply_auth(
    headers: Dict[str, str],
    query_params: Dict[str, Any],
    auth_type: str,
    auth_config: Dict[str, Any],
) -> Dict[str, Any]:
    request_kwargs: Dict[str, Any] = {}
    auth_token = str(auth_config.get("auth_token", "") or "")
    auth_username = str(auth_config.get("auth_username", "") or "")
    auth_password = str(auth_config.get("auth_password", "") or "")
    auth_api_key_name = str(auth_config.get("auth_api_key_name", "") or "")
    auth_api_key_value = str(auth_config.get("auth_api_key_value", "") or "")
    auth_api_key_location = str(auth_config.get("auth_api_key_location", "header") or "header").lower()

    if auth_type == "none":
        return request_kwargs

    if auth_type == "bearer":
        if not auth_token:
            raise ParamValidationError("auth_type=bearer 时 auth_token 不能为空")
        headers.setdefault("Authorization", f"Bearer {auth_token}")
        return request_kwargs

    if auth_type == "basic":
        if not auth_username:
            raise ParamValidationError("auth_type=basic 时 auth_username 不能为空")
        if not auth_password:
            raise ParamValidationError("auth_type=basic 时 auth_password 不能为空")
        request_kwargs["auth"] = (auth_username, auth_password)
        return request_kwargs

    if auth_type == "api_key":
        if not auth_api_key_name:
            raise ParamValidationError("auth_type=api_key 时 auth_api_key_name 不能为空")
        if not auth_api_key_value:
            raise ParamValidationError("auth_type=api_key 时 auth_api_key_value 不能为空")
        if auth_api_key_location == "header":
            headers.setdefault(auth_api_key_name, auth_api_key_value)
        else:
            query_params.setdefault(auth_api_key_name, auth_api_key_value)
        return request_kwargs

    raise ParamValidationError(f"不支持的 auth_type: {auth_type}")


def _build_response_data(response: requests.Response, elapsed_seconds: float, error_message: str = "") -> Dict[str, Any]:
    return {
        "status": response.status_code,
        "result": response.text,
        "total_time": round(elapsed_seconds, 6),
        "response_size": len(response.content),
        "response_headers": json.dumps(dict(response.headers), ensure_ascii=False),
        "final_url": response.url,
        "error_message": error_message,
    }


def http_request(
    url: str,
    method: str,
    query_params: str,
    headers: str,
    body: str,
    body_type: str,
    auth_type: str,
    auth_config: Any,
    timeout_seconds: int,
) -> Dict[str, Any]:
    """Send a synchronous HTTP request for common REST integrations."""
    if not isinstance(url, str) or not url.strip():
        raise ParamValidationError("url 不能为空")

    method = (method or "POST").upper()
    if method not in ALLOWED_METHODS:
        raise ParamValidationError(f"不支持的 method: {method}")

    body_type = (body_type or "json").lower()
    if body_type not in ALLOWED_BODY_TYPES:
        raise ParamValidationError(f"不支持的 body_type: {body_type}")

    auth_type = (auth_type or "none").lower()
    if auth_type not in ALLOWED_AUTH_TYPES:
        raise ParamValidationError(f"不支持的 auth_type: {auth_type}")

    try:
        timeout_seconds = int(timeout_seconds)
    except (TypeError, ValueError):
        raise ParamValidationError("timeout_seconds 必须是 1 到 300 之间的整数")
    if not (1 <= timeout_seconds <= 300):
        raise ParamValidationError("timeout_seconds 必须是 1 到 300 之间的整数")

    parsed_query_params = _parse_json_object(query_params or "{}", "query_params")
    parsed_headers = _normalize_headers(_parse_json_object(headers or "{}", "headers"))
    parsed_auth_config = _normalize_auth_config(auth_config)
    auth_api_key_location = str(parsed_auth_config.get("auth_api_key_location", "header") or "header").lower()
    if auth_api_key_location not in ALLOWED_API_KEY_LOCATIONS:
        raise ParamValidationError(f"不支持的 auth_api_key_location: {auth_api_key_location}")

    request_kwargs = _apply_auth(
        headers=parsed_headers,
        query_params=parsed_query_params,
        auth_type=auth_type,
        auth_config=parsed_auth_config,
    )
    body_kwargs, content_type = _build_body(body or "", body_type)
    if content_type:
        parsed_headers.setdefault("Content-Type", content_type)
    request_kwargs.update(body_kwargs)

    start_time = time.perf_counter()
    try:
        response = requests.request(
            method=method,
            url=url.strip(),
            params=parsed_query_params,
            headers=parsed_headers,
            timeout=timeout_seconds,
            **request_kwargs,
        )
    except requests.RequestException as exc:
        elapsed_seconds = time.perf_counter() - start_time
        error_message = str(exc) or exc.__class__.__name__
        data = default_response_data(url.strip(), error_message=error_message)
        data["total_time"] = round(elapsed_seconds, 6)
        raise HttpRequestError(error_message, data) from exc

    elapsed_seconds = time.perf_counter() - start_time
    if response.ok:
        return _build_response_data(response, elapsed_seconds)

    error_message = f"HTTP {response.status_code} {response.reason}".strip()
    raise HttpRequestError(error_message, _build_response_data(response, elapsed_seconds, error_message=error_message))
