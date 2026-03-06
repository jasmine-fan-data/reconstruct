# -*- coding: utf-8 -*-
"""
Structured Extractor 算子响应格式与错误类定义。

算子对外不抛异常，所有错误通过 code + msg 返回。
"""

from __future__ import annotations


class ResponseCode:
    """响应状态码"""

    SUCCESS = 200
    PARAM_FAIL = 400
    BUSINESS_FAIL = 500

    # 自定义错误码（从 501 开始）
    LLM_SERVICE_ERROR = 501
    RESULT_PARSE_ERROR = 502


class ResponseMessage:
    """响应消息模板"""

    SUCCESS = "请求成功"
    PARAM_FAIL = "参数校验失败"
    BUSINESS_FAIL = "业务处理失败"
    LLM_SERVICE_ERROR = "LLM服务调用失败"
    RESULT_PARSE_ERROR = "提取结果解析失败"


class StructuredExtractorError(Exception):
    """结构化提取算子基础错误类。"""

    def __init__(self, message: str, detail: str | None = None, code: int = ResponseCode.BUSINESS_FAIL):
        self.message = message
        self.detail = detail
        self.code = code
        super().__init__(message)

    def __str__(self) -> str:
        return f"{self.message}: {self.detail}" if self.detail else self.message


class ParamValidationError(StructuredExtractorError):
    """参数校验错误。"""

    def __init__(self, message: str, param_name: str | None = None, detail: str | None = None):
        self.param_name = param_name
        super().__init__(message=message, detail=detail, code=ResponseCode.PARAM_FAIL)

    def __str__(self) -> str:
        base = super().__str__()
        return f"{self.param_name} - {base}" if self.param_name else base


class LLMServiceError(StructuredExtractorError):
    """LLM 服务调用错误。"""

    def __init__(self, message: str, detail: str | None = None, status_code: int | None = None):
        self.status_code = status_code
        super().__init__(message=message, detail=detail, code=ResponseCode.LLM_SERVICE_ERROR)


class ResultParseError(StructuredExtractorError):
    """LLM 输出解析错误（非 JSON 或不符合 schema）。"""

    def __init__(self, message: str, detail: str | None = None):
        super().__init__(message=message, detail=detail, code=ResponseCode.RESULT_PARSE_ERROR)


class ResMsg:
    """标准响应结构封装（可选使用）。"""

    def __init__(self, data=None, code: int = ResponseCode.SUCCESS, msg: str = ResponseMessage.SUCCESS):
        self._data = data
        self._msg = msg
        self._code = code

    def update(self, code: int | None = None, data=None, msg: str | None = None) -> None:
        if code is not None:
            self._code = code
        if data is not None:
            self._data = data
        if msg is not None:
            self._msg = msg

    def add_field(self, name: str | None = None, value=None) -> None:
        if name is not None and value is not None:
            self.__dict__[name] = value

    @property
    def data(self) -> dict:
        body = self.__dict__.copy()
        body["data"] = body.pop("_data")
        body["msg"] = body.pop("_msg")
        body["code"] = body.pop("_code")
        return body

