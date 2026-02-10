# -*- coding: utf-8 -*-

class ResponseCode(object):
    SUCCESS = 200
    PARAM_FAIL = 400
    BUSINESS_FAIL = 500

    # 部分成功（使用 HTTP 标准 206 状态码）
    PARTIAL_SUCCESS = 206

    # 详细的索引错误代码
    INDEX_CONNECTION_ERROR = 510     # 索引连接错误
    INDEX_NOT_FOUND = 511            # 索引不存在
    INDEX_TIMEOUT = 512              # 索引检索超时
    EMBEDDING_SERVICE_ERROR = 513    # Embedding服务错误
    VECTOR_STORE_ERROR = 514         # 向量库错误
    FILTER_EXPRESSION_ERROR = 515    # 过滤条件表达式错误
    UNKNOWN_ERROR = 599              # 未知错误


class ResponseMessage(object):
    SUCCESS = "请求成功"
    PARAM_FAIL = "参数校验失败"
    BUSINESS_FAIL = "业务处理失败"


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
