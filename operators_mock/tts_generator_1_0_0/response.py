# -*- coding: utf-8 -*-
"""
响应封装和自定义错误码定义

定义算子统一的响应结构和错误码，确保所有错误在算子内部处理，
不向外部抛出异常，而是返回结构化的错误信息。
"""


class ResponseCode:
    """响应状态码"""
    SUCCESS = 200
    PARAM_FAIL = 400
    BUSINESS_FAIL = 500
    TTS_SERVICE_FAIL = 501
    STORAGE_SERVICE_FAIL = 502
    TEXT_TOO_LONG = 503


class ResponseMessage:
    """响应默认消息"""
    SUCCESS = "请求成功"
    PARAM_FAIL = "参数校验失败"
    BUSINESS_FAIL = "业务处理失败"
    TTS_SERVICE_FAIL = "TTS 服务调用失败"
    STORAGE_SERVICE_FAIL = "对象存储服务调用失败"
    TEXT_TOO_LONG = "输入文本长度超过限制"


class ResMsg:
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

        Args:
            code: 状态码
            data: 响应数据
            msg: 响应消息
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
