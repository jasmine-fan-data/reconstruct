# -*- coding: utf-8 -*-

class ResponseCode(object):
    """算子响应状态码"""
    SUCCESS = 200
    
    # 参数错误 (4xx)
    PARAM_EMPTY = 400  # 必填参数为空
    PARAM_TYPE_ERROR = 401  # 参数类型错误
    PARAM_FORMAT_ERROR = 402  # 参数格式错误
    JSON_PARSE_ERROR = 403  # JSON解析失败
    
    # 业务错误 (5xx)
    BUSINESS_FAIL = 500  # 通用业务处理失败
    SERVICE_CONFIG_ERROR = 501  # 服务配置错误
    API_CALL_ERROR = 502  # API调用失败
    DATA_PROCESS_ERROR = 503  # 数据处理失败
    SCENE_PROCESS_ERROR = 504  # 场景处理失败
    
    # 未知错误
    UNKNOWN_ERROR = 999  # 未知异常


class ResponseMessage(object):
    """算子响应消息"""
    SUCCESS = "请求成功"
    
    # 参数错误消息
    PARAM_EMPTY = "必填参数为空"
    PARAM_TYPE_ERROR = "参数类型错误"
    PARAM_FORMAT_ERROR = "参数格式错误"
    JSON_PARSE_ERROR = "JSON解析失败"
    
    # 业务错误消息
    BUSINESS_FAIL = "业务处理失败"
    SERVICE_CONFIG_ERROR = "服务配置错误"
    API_CALL_ERROR = "API调用失败"
    DATA_PROCESS_ERROR = "数据处理失败"
    SCENE_PROCESS_ERROR = "场景处理失败"
    
    # 未知错误消息
    UNKNOWN_ERROR = "系统未知异常"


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
    INIT = 100
    ESF_CONNECTION_ERROR = 101  # ESF连接失败
    ESF_ERROR = 102  # ESF返回失败
    BUSINESS_ERROR = 103  # 业务返回失败
    ANJING_FAIL = 104
    NO_PERMISSION = 105
    PARTIAL_PERMISSION = 106
    DATA_MISSING = 107  # 数据缺失（201）
    SUCCESS = 200  # 成功
    NETWORK_ERROR = 400  # 网络请求异常
    PARSE_ERROR = 500  # 响应解析失败


class ESFStatusMessage(object):
    """ESF接口状态信息"""
    INIT = "初始状态"
    ESF_CONNECTION_ERROR = "ESF连接失败"
    ESF_ERROR = "ESF返回失败"
    BUSINESS_ERROR = "业务返回失败"
    ANJING_FAIL = "安鲸接口失败"
    NO_PERMISSION = "当前暂无权限"
    PARTIAL_PERMISSION = "部分数据无权限"
    DATA_MISSING = "部分或全部数据未引入"
    SUCCESS = "查询成功"
    NETWORK_ERROR = "网络请求异常"
    PARSE_ERROR = "响应解析失败"

