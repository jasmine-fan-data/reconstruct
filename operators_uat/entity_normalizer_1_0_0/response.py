# -*- coding: utf-8 -*-


class ResponseCode(object):
    """响应状态码常量"""
    SUCCESS = 200
    PARAM_FAIL = 400
    BUSINESS_FAIL = 500


class ResponseMessage(object):
    """响应消息常量"""
    SUCCESS = "请求成功"
    PARAM_FAIL = "参数校验失败"
    BUSINESS_FAIL = "业务处理失败"

    ESF_SERVICE_FAIL = "Embedding服务错误"
    CONFIG_PARSE_FAIL = "配置解析错误"


class EntityNormalizerException(Exception):
    """实体标准化算子异常基类。"""

    def __init__(self, message: str, code: int = ResponseCode.BUSINESS_FAIL):
        self.message = message
        self.code = code
        super().__init__(message)


class ESFServiceException(EntityNormalizerException):
    """Embedding 服务调用异常。"""

    def __init__(self, message: str = ResponseMessage.ESF_SERVICE_FAIL):
        super().__init__(message)


class ConfigParseException(EntityNormalizerException):
    """配置解析异常。"""

    def __init__(self, message: str = ResponseMessage.CONFIG_PARSE_FAIL):
        super().__init__(message)


class ResMsg(object):
    """
    标准响应结构封装
    返回结构格式:
    {
        "code": 200,
        "msg": "请求成功",
        "data": {...},
        ...  # 可扩展字段
    }
    """

    def __init__(self, data=None, code=ResponseCode.SUCCESS, msg=ResponseMessage.SUCCESS):
        self._data = data
        self._msg = msg
        self._code = code

    def update(self, code=None, data=None, msg=None):
        """更新响应内容"""
        if code is not None:
            self._code = code
        if data is not None:
            self._data = data
        if msg is not None:
            self._msg = msg

    def add_field(self, name=None, value=None):
        """增加额外字段，方便扩展"""
        if name is not None and value is not None:
            self.__dict__[name] = value

    @property
    def data(self):
        """转换为标准字典结构"""
        body = self.__dict__.copy()
        body["data"] = body.pop("_data")
        body["msg"] = body.pop("_msg")
        body["code"] = body.pop("_code")
        return body
