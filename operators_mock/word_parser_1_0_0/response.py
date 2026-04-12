# -*- coding: utf-8 -*-


class ResponseCode:
    """响应状态码。"""

    SUCCESS = 200
    PARAM_FAIL = 400
    BUSINESS_FAIL = 500
    FILE_DOWNLOAD_ERROR = 501
    WORD_PARSE_ERROR = 502
    STORAGE_SERVICE_ERROR = 503


class ResponseMessage:
    """响应消息模板。"""

    SUCCESS = "请求成功"
    PARAM_FAIL = "参数校验失败"
    BUSINESS_FAIL = "业务处理失败"
    FILE_DOWNLOAD_ERROR = "文件下载失败"
    WORD_PARSE_ERROR = "Word 解析失败"
    STORAGE_SERVICE_ERROR = "存储服务错误"


class WordParserError(Exception):
    """word_parser 算子基础异常。"""

    def __init__(self, message: str, detail: str | None = None, code: int = ResponseCode.BUSINESS_FAIL):
        self.message = message
        self.detail = detail
        self.code = code
        super().__init__(message)

    def __str__(self) -> str:
        return f"{self.message}: {self.detail}" if self.detail else self.message


class ParamValidationError(WordParserError):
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

    def add_field(self, name=None, value=None):
        """
        增加额外字段，方便扩展

        Args:
            name: 字段名
            value: 字段值
        """
        if name is not None and value is not None:
            self.__dict__[name] = value

    @property
    def data(self):
        """
        转换为标准字典结构

        Returns:
            dict: 包含 code, msg, data 的字典
        """
        body = self.__dict__.copy()

        # 标准输出字段格式
        body["data"] = body.pop("_data")
        body["msg"] = body.pop("_msg")
        body["code"] = body.pop("_code")

        return body
