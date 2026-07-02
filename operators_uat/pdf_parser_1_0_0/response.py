# -*- coding: utf-8 -*-


class ResponseCode(object):
    """响应状态码常量"""
    SUCCESS = 200           # 请求成功
    PARTIAL_SUCCESS = 206   # 请求部分成功
    PARAM_FAIL = 400        # 参数校验失败
    BUSINESS_FAIL = 500     # 业务处理失败

    # 自定义错误代码
    FILE_DOWNLOAD_ERROR = 501      # 文件下载失败
    FILE_DECODE_ERROR = 502        # 文件解码失败
    PDF_PARSE_ERROR = 503          # PDF 解析失败
    OCR_SERVICE_ERROR = 504        # OCR 服务调用失败
    STORAGE_SERVICE_ERROR = 505    # 存储服务错误
    INVALID_PAGE_RANGE = 506       # 无效页码范围


class ResponseMessage(object):
    """响应消息常量"""
    SUCCESS = "请求成功"
    PARTIAL_SUCCESS = "请求部分成功"
    PARAM_FAIL = "参数校验失败"
    BUSINESS_FAIL = "业务处理失败"

    # 自定义错误消息
    FILE_DOWNLOAD_ERROR = "文件下载失败"
    FILE_DECODE_ERROR = "文件解码失败"
    PDF_PARSE_ERROR = "PDF 解析失败"
    OCR_SERVICE_ERROR = "OCR 服务调用失败"
    STORAGE_SERVICE_ERROR = "存储服务错误"
    INVALID_PAGE_RANGE = "无效页码范围"


class ResMsg(object):
    """
    标准响应结构封装
    返回结构格式:
    {
        "code": 200,
        "msg": "请求成功",
        "data": {...},
    }
    """
    def __init__(self, data=None, code=ResponseCode.SUCCESS, msg=ResponseMessage.SUCCESS):
        self._data = data if data is not None else {}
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
