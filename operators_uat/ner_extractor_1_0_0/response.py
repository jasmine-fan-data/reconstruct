# -*- coding: utf-8 -*-
"""
NER Extractor 算子响应封装与错误类型定义

定义统一的响应格式和自定义错误类型，算子不向外部抛出错误，
所有错误通过响应码和错误信息返回。
"""


class ResponseCode:
    """响应状态码"""
    SUCCESS = 200
    PARAM_FAIL = 400
    BUSINESS_FAIL = 500


class ResponseMessage:
    """响应状态描述"""
    SUCCESS = "请求成功"
    PARAM_FAIL = "参数校验失败"
    BUSINESS_FAIL = "业务处理失败"


class NERError(Exception):
    """NER 算子错误基类"""
    
    def __init__(self, message: str, detail: str = ""):
        self.message = message
        self.detail = detail
        super().__init__(self.message)
    
    def __str__(self):
        if self.detail:
            return f"{self.message}: {self.detail}"
        return self.message


class ParamValidationError(NERError):
    """参数校验错误"""
    
    def __init__(self, param_name: str, reason: str = ""):
        message = f"参数校验失败: {param_name}"
        super().__init__(message, reason)
        self.param_name = param_name


class LLMServiceError(NERError):
    """LLM 服务调用错误"""
    
    def __init__(self, reason: str, status_code: int = None):
        message = "LLM服务调用失败"
        detail = reason
        if status_code:
            detail = f"状态码: {status_code}, {reason}"
        super().__init__(message, detail)
        self.status_code = status_code


class EntityParseError(NERError):
    """实体解析错误"""
    
    def __init__(self, reason: str, raw_content: str = ""):
        message = "实体解析失败"
        detail = reason
        if raw_content:
            # 截取前200个字符用于调试
            truncated = raw_content[:200] + "..." if len(raw_content) > 200 else raw_content
            detail = f"{reason}, 原始内容: {truncated}"
        super().__init__(message, detail)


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

        # 标准输出字段格式
        body["data"] = body.pop("_data")
        body["msg"] = body.pop("_msg")
        body["code"] = body.pop("_code")

        return body
