from typing import Generic, TypeVar, Optional, Union

from pydantic import BaseModel, Field

T = TypeVar('T')


class BaseResponse(BaseModel, Generic[T]):
    """统一响应结构"""
    success: bool = Field(..., description="请求是否成功")
    code: int = Field(..., description="状态码")
    message: str = Field(..., description="响应消息")
    data: Optional[Union[T, str]] = Field(None, description="响应数据或错误详情")

    @classmethod
    def success_response(cls, data: T = None, message: str = "success"):
        """成功响应"""
        return cls(
            success=True,
            code=200,
            message=message,
            data=data
        )

    @classmethod
    def error_response(cls, code: int, message: str, detail: str = None):
        """错误响应"""
        return cls(
            success=False,
            code=code,
            message=message,
            data=detail
        )
