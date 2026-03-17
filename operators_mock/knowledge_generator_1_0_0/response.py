# -*- coding: utf-8 -*-


class ResponseCode:
    """响应状态码。"""

    SUCCESS = 200
    PARAM_FAIL = 400
    BUSINESS_FAIL = 500
    LLM_SERVICE_ERROR = 501
    RESULT_PARSE_ERROR = 502
    TEXT_SPLIT_ERROR = 503
    EMPTY_RESULT_ERROR = 504


class ResponseMessage:
    """响应消息模板。"""

    SUCCESS = "请求成功"
    PARAM_FAIL = "参数校验失败"
    BUSINESS_FAIL = "业务处理失败"
    LLM_SERVICE_ERROR = "大模型服务调用失败"
    RESULT_PARSE_ERROR = "大模型结果解析失败"
    TEXT_SPLIT_ERROR = "文本切分失败"
    EMPTY_RESULT_ERROR = "未生成有效知识点"


class KnowledgeGeneratorError(Exception):
    """知识点加工算子基础异常。"""

    def __init__(self, message: str, detail: str | None = None, code: int = ResponseCode.BUSINESS_FAIL):
        self.message = message
        self.detail = detail
        self.code = code
        super().__init__(message)

    def __str__(self) -> str:
        return f"{self.message}: {self.detail}" if self.detail else self.message


class ParamValidationError(KnowledgeGeneratorError):
    """参数校验异常。"""

    def __init__(self, message: str, param_name: str | None = None, detail: str | None = None):
        self.param_name = param_name
        super().__init__(message=message, detail=detail, code=ResponseCode.PARAM_FAIL)

    def __str__(self) -> str:
        base = super().__str__()
        return f"{self.param_name} - {base}" if self.param_name else base


class LLMServiceError(KnowledgeGeneratorError):
    """LLM 服务调用异常。"""

    def __init__(self, message: str, detail: str | None = None, status_code: int | None = None):
        self.status_code = status_code
        super().__init__(message=message, detail=detail, code=ResponseCode.LLM_SERVICE_ERROR)


class ResultParseError(KnowledgeGeneratorError):
    """大模型结果解析异常。"""

    def __init__(self, message: str, detail: str | None = None):
        super().__init__(message=message, detail=detail, code=ResponseCode.RESULT_PARSE_ERROR)


class TextSplitError(KnowledgeGeneratorError):
    """文本切分异常。"""

    def __init__(self, message: str, detail: str | None = None):
        super().__init__(message=message, detail=detail, code=ResponseCode.TEXT_SPLIT_ERROR)


class EmptyResultError(KnowledgeGeneratorError):
    """结果为空异常。"""

    def __init__(self, message: str, detail: str | None = None):
        super().__init__(message=message, detail=detail, code=ResponseCode.EMPTY_RESULT_ERROR)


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

    @property
    def data(self) -> dict:
        return {"code": self._code, "msg": self._msg, "data": self._data}
