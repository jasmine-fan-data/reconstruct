"""算子标准响应封装。"""

from typing import Any, Dict, Optional


class ResponseCode:
    SUCCESS = 200
    BAD_REQUEST = 400
    INTERNAL_ERROR = 500


class ResponseMessage:
    SUCCESS = "请求成功"
    BAD_REQUEST = "请求参数不合法"
    INTERNAL_ERROR = "请求失败"


def build_response(code: int, msg: str, data: Optional[Any] = None) -> Dict[str, Any]:
    return {
        "code": code,
        "msg": msg,
        "data": {} if data is None else data,
    }


def success_response(data: Any, msg: str = ResponseMessage.SUCCESS) -> Dict[str, Any]:
    return build_response(ResponseCode.SUCCESS, msg, data)


def error_response(
    msg: str,
    code: int = ResponseCode.INTERNAL_ERROR,
    data: Optional[Any] = None,
) -> Dict[str, Any]:
    return build_response(code, msg, data)

