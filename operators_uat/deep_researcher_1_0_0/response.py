# -*- coding: utf-8 -*-

class ResponseCode(object):
    SUCCESS = 200
    PARAM_FAIL = 400
    BUSINESS_FAIL = 500
    INDEX_CONNECTION_ERROR = 510     # 向量库连接错误
    EMBEDDING_SERVICE_ERROR = 513    # Embedding服务错误
    RERANK_SERVICE_ERROR = 514        # Rerank服务错误
    ESF_SERVICE_ERROR = 515        # ESF服务错误
    LLM_SERVICE_ERROR = 516        # LLM服务错误

class ResponseMessage(object):
    SUCCESS = "请求成功"
    PARAM_FAIL = "参数校验失败"
    BUSINESS_FAIL = "业务处理失败"
    INDEX_CONNECTION_ERROR = "向量库连接错误"
    EMBEDDING_SERVICE_ERROR = "Embedding服务错误"
    RERANK_SERVICE_ERROR = "Rerank服务错误"
    ESF_SERVICE_ERROR = "ESF服务错误"
    LLM_SERVICE_ERROR = "LLM服务错误"

class DeepResearcherException(Exception):
    """深度研究算子自定义异常基类"""
    def __init__(self, message: str, code: int = ResponseCode.BUSINESS_FAIL):
        self.message = message
        self.code = code
        super().__init__(self.message)

class IndexConnectionException(DeepResearcherException):
    """索引连接异常"""
    def __init__(self, message: str = None):
        super().__init__(
            message or ResponseMessage.INDEX_CONNECTION_ERROR,
            ResponseCode.INDEX_CONNECTION_ERROR
        )

class EmbeddingServiceException(DeepResearcherException):
    """Embedding服务异常"""
    def __init__(self, message: str = None):
        super().__init__(
            message or ResponseMessage.EMBEDDING_SERVICE_ERROR,
            ResponseCode.EMBEDDING_SERVICE_ERROR
        )

class RerankServiceException(DeepResearcherException):
    """Rerank服务异常"""
    def __init__(self, message: str = None):
        super().__init__(
            message or ResponseMessage.RERANK_SERVICE_ERROR,
            ResponseCode.RERANK_SERVICE_ERROR
        )

class ESFServiceException(DeepResearcherException):
    """ESF服务异常"""
    def __init__(self, message: str = None):
        super().__init__(
            message or ResponseMessage.ESF_SERVICE_ERROR,
            ResponseCode.ESF_SERVICE_ERROR
        )

class LLMServiceException(DeepResearcherException):
    """ESF服务异常"""
    def __init__(self, message: str = None):
        super().__init__(
            message or ResponseMessage.ESF_SERVICE_ERROR,
            ResponseCode.ESF_SERVICE_ERROR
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