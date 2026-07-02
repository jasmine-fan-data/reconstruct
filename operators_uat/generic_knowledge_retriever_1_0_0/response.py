# -*- coding: utf-8 -*-

class ResponseCode(object):
    """响应状态码"""
    SUCCESS = 200
    PARAM_FAIL = 400
    BUSINESS_FAIL = 500

    # 部分成功
    PARTIAL_SUCCESS = 206

    # 详细的索引错误代码
    INDEX_CONNECTION_ERROR = 510     # 索引连接错误
    INDEX_NOT_FOUND = 511            # 索引不存在
    INDEX_TIMEOUT = 512              # 索引检索超时
    EMBEDDING_SERVICE_ERROR = 513    # Embedding服务错误
    VECTOR_STORE_ERROR = 514         # 向量库错误
    FILTER_EXPRESSION_ERROR = 515    # 过滤条件表达式错误
    FULLTEXT_SEARCH_ERROR = 516      # 全文检索错误
    CONFIG_PARSE_ERROR = 517         # 配置解析错误
    UNKNOWN_ERROR = 599              # 未知错误


class ResponseMessage(object):
    """响应消息"""
    SUCCESS = "请求成功"
    PARAM_FAIL = "参数校验失败"
    BUSINESS_FAIL = "业务处理失败"

    # 详细错误消息（与 ResponseCode 一一对应）
    INDEX_CONNECTION_ERROR = "索引连接错误"
    INDEX_NOT_FOUND = "索引不存在"
    INDEX_TIMEOUT = "索引检索超时"
    EMBEDDING_SERVICE_ERROR = "Embedding服务错误"
    VECTOR_STORE_ERROR = "向量库错误"
    FILTER_EXPRESSION_ERROR = "过滤条件表达式错误"
    FULLTEXT_SEARCH_ERROR = "全文检索错误"
    CONFIG_PARSE_ERROR = "配置解析错误"
    UNKNOWN_ERROR = "未知错误"


# ==================== 自定义异常类 ====================

class GenericKnowledgeRetrieverException(Exception):
    """通用知识检索算子自定义异常基类"""
    def __init__(self, message: str, code: int = ResponseCode.BUSINESS_FAIL):
        self.message = message
        self.code = code
        super().__init__(self.message)


class IndexConnectionException(GenericKnowledgeRetrieverException):
    """索引连接异常"""
    def __init__(self, message: str = None):
        super().__init__(
            message or ResponseMessage.INDEX_CONNECTION_ERROR,
            ResponseCode.INDEX_CONNECTION_ERROR
        )


class IndexNotFoundException(GenericKnowledgeRetrieverException):
    """索引不存在异常"""
    def __init__(self, message: str = None):
        super().__init__(
            message or ResponseMessage.INDEX_NOT_FOUND,
            ResponseCode.INDEX_NOT_FOUND
        )


class IndexTimeoutException(GenericKnowledgeRetrieverException):
    """索引检索超时异常"""
    def __init__(self, message: str = None):
        super().__init__(
            message or ResponseMessage.INDEX_TIMEOUT,
            ResponseCode.INDEX_TIMEOUT
        )


class EmbeddingServiceException(GenericKnowledgeRetrieverException):
    """Embedding服务异常"""
    def __init__(self, message: str = None):
        super().__init__(
            message or ResponseMessage.EMBEDDING_SERVICE_ERROR,
            ResponseCode.EMBEDDING_SERVICE_ERROR
        )


class VectorStoreException(GenericKnowledgeRetrieverException):
    """向量库异常"""
    def __init__(self, message: str = None):
        super().__init__(
            message or ResponseMessage.VECTOR_STORE_ERROR,
            ResponseCode.VECTOR_STORE_ERROR
        )


class FilterExpressionException(GenericKnowledgeRetrieverException):
    """过滤条件表达式异常"""
    def __init__(self, message: str = None):
        super().__init__(
            message or ResponseMessage.FILTER_EXPRESSION_ERROR,
            ResponseCode.FILTER_EXPRESSION_ERROR
        )


class FulltextSearchException(GenericKnowledgeRetrieverException):
    """全文检索异常"""
    def __init__(self, message: str = None):
        super().__init__(
            message or ResponseMessage.FULLTEXT_SEARCH_ERROR,
            ResponseCode.FULLTEXT_SEARCH_ERROR
        )


class ConfigParseException(GenericKnowledgeRetrieverException):
    """配置解析异常"""
    def __init__(self, message: str = None):
        super().__init__(
            message or ResponseMessage.CONFIG_PARSE_ERROR,
            ResponseCode.CONFIG_PARSE_ERROR
        )


class UnknownException(GenericKnowledgeRetrieverException):
    """未知异常"""
    def __init__(self, message: str = None):
        super().__init__(
            message or ResponseMessage.UNKNOWN_ERROR,
            ResponseCode.UNKNOWN_ERROR
        )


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
