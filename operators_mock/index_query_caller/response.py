# -*- coding: utf-8 -*-

"""
响应数据模型
"""

from typing import List, Dict, Any, Optional
from pydantic import BaseModel, Field


class RawDataItem(BaseModel):
    """原始数据项"""
    msg: str = Field(..., description="返回消息")
    code: str = Field(..., description="状态码")
    data: List[Dict[str, Any]] = Field(..., description="数据数组")
    function_info: Dict[str, Any] = Field(..., description="原始函数信息")
    scene: str = Field(..., description="场景标识")
    request_type: str = Field(..., description="接口类型（mdi/ggxx）")


class IndexQueryCallerResponse(BaseModel):
    """指标查询调用算子响应"""
    raw_data: List[RawDataItem] = Field(..., description="接口返回的原始数据")


class ResponseCode:
    """响应状态码"""
    SUCCESS = 200
    PARAM_FAIL = 400
    BUSINESS_FAIL = 500


class ResponseMessage:
    """响应消息"""
    SUCCESS = "请求成功"
    PARAM_FAIL = "参数校验失败"
    BUSINESS_FAIL = "业务处理失败"


class ESFStatusCode:
    """ESF接口状态码"""
    INIT = "100"  # 初始状态
    CONNECTION_FAIL = "101"  # 接口连接失败
    ESF_FAIL = "102"  # ESF返回失败
    EMPTY_RESPONSE = "103"  # 接口返回为空
    ANJING_FAIL = "104"  # 安鲸接口失败
    NO_PERMISSION = "105"  # 无权限
    PARTIAL_PERMISSION = "106"  # 部分权限
    DATA_MISSING = "107"  # 部分或全部数据缺失
    SUCCESS = "200"  # 返回正常


class ESFStatusMessage:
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

