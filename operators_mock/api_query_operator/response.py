# -*- coding: utf-8 -*-

class ResponseCode(object):
    SUCCESS = 200
    PARAM_FAIL = 400
    BUSINESS_FAIL = 500


class ResponseMessage(object):
    SUCCESS = "请求成功"
    PARAM_FAIL = "参数校验失败"
    BUSINESS_FAIL = "业务处理失败"


class ESFStatusCode(object):
    """ESF接口状态码"""
    INIT = 100  # 初始状态
    CONNECTION_FAIL = 101  # 接口连接失败
    ESF_FAIL = 102  # ESF返回失败
    EMPTY_RESPONSE = 103  # 接口返回为空
    ANJING_FAIL = 104  # 安鲸接口失败
    NO_PERMISSION = 105  # 无权限
    PARTIAL_PERMISSION = 106  # 部分权限
    DATA_MISSING = 107  # 部分或全部数据缺失
    SUCCESS = 200  # 返回正常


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

