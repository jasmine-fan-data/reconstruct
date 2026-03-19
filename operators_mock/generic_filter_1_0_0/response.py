# -*- coding: utf-8 -*-
"""
generic_filter 算子响应格式定义

定义统一的响应结构、状态码和消息常量，确保算子不向外部抛出异常，
所有错误通过状态码和 msg 返回。
"""


class ResponseCode:
    """响应状态码"""
    SUCCESS = 200
    PARTIAL_SUCCESS = 206
    PARAM_FAIL = 400
    BUSINESS_FAIL = 500


class ResponseMessage:
    """响应消息模板"""
    SUCCESS = "请求成功"
    PARTIAL_SUCCESS = "请求部分成功"
    PARAM_FAIL = "参数校验失败"
    BUSINESS_FAIL = "业务处理失败"


class ResMsg:
    """标准响应结构封装。

    返回结构格式::

        {
            "code": 200,
            "msg": "请求成功",
            "data": {...}
        }
    """

    def __init__(self, data=None, code=ResponseCode.SUCCESS, msg=ResponseMessage.SUCCESS):
        self._data = data
        self._msg = msg
        self._code = code

    def update(self, code=None, data=None, msg=None):
        """更新响应内容。"""
        if code is not None:
            self._code = code
        if data is not None:
            self._data = data
        if msg is not None:
            self._msg = msg

    def add_field(self, name=None, value=None):
        """增加额外字段，方便扩展。"""
        if name is not None and value is not None:
            self.__dict__[name] = value

    @property
    def data(self):
        """转换为标准字典结构。"""
        body = self.__dict__.copy()
        body["data"] = body.pop("_data")
        body["msg"] = body.pop("_msg")
        body["code"] = body.pop("_code")
        return body
