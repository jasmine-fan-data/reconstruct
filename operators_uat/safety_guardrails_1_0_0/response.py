# -*- coding: utf-8 -*-

from __future__ import annotations


class ResponseCode:
    SUCCESS = 200
    PARAM_FAIL = 400
    BUSINESS_FAIL = 500


class ResponseMessage:
    SUCCESS = "请求成功"
    PARAM_FAIL = "参数校验失败"
    BUSINESS_FAIL = "业务处理失败"


class GuardrailError(Exception):
    def __init__(self, message: str, detail: str | None = None):
        self.message = message
        self.detail = detail
        super().__init__(message)

    def __str__(self) -> str:
        if self.detail:
            return f"{self.message}: {self.detail}"
        return self.message


class ParamValidationError(GuardrailError):
    pass


class LLMServiceError(GuardrailError):
    def __init__(
        self,
        message: str,
        detail: str | None = None,
        degraded_reason: str = "llm_service_error",
    ):
        self.degraded_reason = degraded_reason
        super().__init__(message, detail=detail)


class ResMsg:
    def __init__(self, data=None, code=ResponseCode.SUCCESS, msg=ResponseMessage.SUCCESS):
        self._data = data
        self._msg = msg
        self._code = code

    def update(self, code=None, data=None, msg=None):
        if code is not None:
            self._code = code
        if data is not None:
            self._data = data
        if msg is not None:
            self._msg = msg

    @property
    def data(self):
        return {"code": self._code, "msg": self._msg, "data": self._data}
