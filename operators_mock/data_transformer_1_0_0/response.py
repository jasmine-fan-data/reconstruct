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


class ResMsg(object):
    """
    标准响应结构封装（可选使用）
    返回结构格式:
    {
        "code": 200,
        "msg": "请求成功",
        "data": {...},
    }
    """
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

    def add_field(self, name=None, value=None):
        if name is not None and value is not None:
            self.__dict__[name] = value

    @property
    def data(self):
        body = self.__dict__.copy()
        body["data"] = body.pop("_data")
        body["msg"] = body.pop("_msg")
        body["code"] = body.pop("_code")
        return body
