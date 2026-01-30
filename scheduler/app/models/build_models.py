# -*- coding: utf-8 -*-

from enum import Enum
from typing import List, Optional
from pydantic import BaseModel, Field


class BuildStatus(str, Enum):
    """构建状态"""
    BUILDING = "building"
    SUCCESS = "success"
    FAILED = "fail"


class OperatorBuildInfo(BaseModel):
    """算子构建信息"""
    code: str = Field(..., description="算子代码")
    version: Optional[str] = Field(None, description="算子版本")
    published_path: Optional[str] = Field(None, description="OBS中的完整路径")


class OperatorBuildRequest(BaseModel):
    """算子构建请求"""
    trace_id: Optional[str] = Field(None, description="链路跟踪ID")
    build_version: str = Field(..., description="Wheel包版本号")
    operators: List[OperatorBuildInfo] = Field(..., description="算子列表")


class OperatorBuildResponse(BaseModel):
    """算子构建响应"""
    build_id: str = Field(..., description="构建ID")
    trace_id: Optional[str] = Field(None, description="链路跟踪ID")
    status: BuildStatus = Field(..., description="构建状态")
    wheel_path: str = Field("", description="Wheel包在OBS中的存储路径")
    wheel_name: str = Field("", description="Wheel包名称")
    build_version: str = Field(..., description="构建的版本号")
    operator_count: int = Field(..., description="包含的算子数量")
    duration_ms: int = Field(0, description="构建耗时(毫秒)")
    error_message: Optional[str] = Field(None, description="错误信息")