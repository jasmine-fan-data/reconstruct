# -*- coding: utf-8 -*-

class ResponseCode(object):
    SUCCESS = 200
    PARAM_FAIL = 400
    BUSINESS_FAIL = 500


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


class ESFStatusCode(object):
    """ESF接口状态码"""
    INIT = "100"
    CONNECTION_FAIL = "101"
    ESF_FAIL = "102"
    EMPTY_RESPONSE = "103"
    ANJING_FAIL = "104"
    NO_PERMISSION = "105"
    PARTIAL_PERMISSION = "106"
    DATA_MISSING = "107"
    SUCCESS = "200"


class ESFStatusMessage(object):
    """ESF接口状态信息"""
    INIT = "初始状态"
    CONNECTION_FAIL = "接口连接失败"
    ESF_FAIL = "ESF返回失败"
    EMPTY_RESPONSE = "接口返回为空"
    ANJING_FAIL = "安鲸接口失败"
    NO_PERMISSION = "当前暂无权限"
    PARTIAL_PERMISSION = "部分数据无权限"
    DATA_MISSING = "部分或全部数据未引入"
    SUCCESS = "查询成功"

