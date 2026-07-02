# -*- coding: utf-8 -*-

class ResponseCode(object):
    """响应状态码"""
    SUCCESS = 200
    PARAM_FAIL = 400           # 参数校验失败
    BUSINESS_FAIL = 500        # 通用业务处理失败
    EMBEDDING_FAIL = 510       # Embedding服务调用失败
    VECTOR_SEARCH_FAIL = 520   # 向量检索失败
    RERANK_FAIL = 530          # Rerank服务调用失败
    CONFIG_PARSE_FAIL = 540    # 配置解析失败


class ResponseMessage(object):
    """响应消息"""
    SUCCESS = "请求成功"
    PARAM_FAIL = "参数校验失败"
    BUSINESS_FAIL = "业务处理失败"
    EMBEDDING_FAIL = "Embedding服务调用失败"
    VECTOR_SEARCH_FAIL = "向量检索服务调用失败"
    RERANK_FAIL = "Rerank服务调用失败"
    CONFIG_PARSE_FAIL = "配置解析失败"


class IndexMapperException(Exception):
    """指标映射算子自定义异常基类"""
    def __init__(self, message: str, code: int = ResponseCode.BUSINESS_FAIL):
        self.message = message
        self.code = code
        super().__init__(self.message)


class EmbeddingException(IndexMapperException):
    """Embedding服务异常"""
    def __init__(self, message: str = ResponseMessage.EMBEDDING_FAIL):
        super().__init__(message, ResponseCode.EMBEDDING_FAIL)


class VectorSearchException(IndexMapperException):
    """向量检索异常"""
    def __init__(self, message: str = ResponseMessage.VECTOR_SEARCH_FAIL):
        super().__init__(message, ResponseCode.VECTOR_SEARCH_FAIL)


class RerankException(IndexMapperException):
    """Rerank服务异常"""
    def __init__(self, message: str = ResponseMessage.RERANK_FAIL):
        super().__init__(message, ResponseCode.RERANK_FAIL)


class ConfigParseException(IndexMapperException):
    """配置解析异常"""
    def __init__(self, message: str = ResponseMessage.CONFIG_PARSE_FAIL):
        super().__init__(message, ResponseCode.CONFIG_PARSE_FAIL)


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
        """
        更新响应内容
        """
        if code is not None:
            self._code = code
        if data is not None:
            self._data = data
        if msg is not None:
            self._msg = msg

    def add_field(self, name=None, value=None):
        """
        增加额外字段，方便扩展
        """
        if name is not None and value is not None:
            self.__dict__[name] = value

    @property
    def data(self):
        """
        转换为标准字典结构
        """
        body = self.__dict__.copy()

        # 标准输出字段格式
        body["data"] = body.pop("_data")
        body["msg"] = body.pop("_msg")
        body["code"] = body.pop("_code")

        return body

