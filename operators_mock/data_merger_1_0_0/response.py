# -*- coding: utf-8 -*-

from __future__ import annotations

from typing import Any


class ResponseCode:
    """响应状态码。"""

    SUCCESS = 200
    PARTIAL_SUCCESS = 206
    PARAM_FAIL = 400
    BUSINESS_FAIL = 500


class ResponseMessage:
    """响应消息模板。"""

    SUCCESS = "请求成功"
    PARTIAL_SUCCESS = "请求部分成功"
    PARAM_FAIL = "参数校验失败"
    BUSINESS_FAIL = "业务处理失败"


class DataMergerError(Exception):
    """数据合并算子基础异常。"""

    def __init__(self, message: str, detail: str | None = None, code: int = ResponseCode.BUSINESS_FAIL):
        self.message = message
        self.detail = detail
        self.code = code
        super().__init__(message)

    def __str__(self) -> str:
        return f"{self.message}: {self.detail}" if self.detail else self.message


class ParamValidationError(DataMergerError):
    """参数校验异常。"""

    def __init__(self, message: str, param_name: str | None = None, detail: str | None = None):
        self.param_name = param_name
        super().__init__(message=message, detail=detail, code=ResponseCode.PARAM_FAIL)

    def __str__(self) -> str:
        base = super().__str__()
        return f"{self.param_name} - {base}" if self.param_name else base


class ResMsg:
    """标准响应结构。"""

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

    def add_field(self, name: str, value: Any) -> None:
        """增加额外字段，方便扩展。"""
        if name and value is not None:
            self.__dict__[name] = value

    @property
    def data(self) -> dict:
        return {"code": self._code, "msg": self._msg, "data": self._data}
