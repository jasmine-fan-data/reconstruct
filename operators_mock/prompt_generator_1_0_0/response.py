# -*- coding: utf-8 -*-
"""
Text Analyzer 算子响应格式与错误类定义

定义统一的响应结构和自定义错误类型，确保算子不向外部抛出异常，
所有错误通过状态码和 msg 返回。
"""


class ResponseCode:
    """响应状态码"""
    SUCCESS = 200
    PARAM_FAIL = 400
    BUSINESS_FAIL = 500
    LLM_SERVICE_ERROR = 501
    ANALYSIS_ERROR = 502


class ResponseMessage:
    """响应消息模板"""
    SUCCESS = "请求成功"
    PARAM_FAIL = "参数校验失败"
    BUSINESS_FAIL = "业务处理失败"
    LLM_SERVICE_ERROR = "LLM服务调用失败"
    ANALYSIS_ERROR = "分析处理失败"


class TextAnalyzerError(Exception):
    """
    文本分析算子基础错误类
    
    所有自定义错误都继承此类，便于统一捕获和处理。
    """
    
    def __init__(self, message: str, detail: str = None, code: int = ResponseCode.BUSINESS_FAIL):
        """
        初始化错误
        
        Args:
            message: 错误消息
            detail: 详细错误信息（用于日志和调试）
            code: 错误状态码
        """
        self.message = message
        self.detail = detail
        self.code = code
        super().__init__(message)
    
    def __str__(self) -> str:
        if self.detail:
            return f"{self.message}: {self.detail}"
        return self.message


class LLMServiceError(TextAnalyzerError):
    """
    LLM 服务调用错误
    
    当调用 LLM 服务失败时抛出，包括：
    - 连接超时
    - 服务不可用
    - 响应格式错误
    - API 认证失败
    """
    
    def __init__(self, message: str, detail: str = None, status_code: int = None):
        """
        初始化 LLM 服务错误
        
        Args:
            message: 错误消息
            detail: 详细错误信息
            status_code: HTTP 状态码（如有）
        """
        self.status_code = status_code
        super().__init__(
            message=message,
            detail=detail,
            code=ResponseCode.LLM_SERVICE_ERROR
        )


class AnalysisError(TextAnalyzerError):
    """
    分析处理错误
    
    当文本分析过程中出现错误时抛出，包括：
    - 分词失败
    - 词性标注失败
    - 关键词提取失败
    - 主题/意图/情感/风险分析失败
    """
    
    def __init__(self, message: str, detail: str = None, analysis_type: str = None):
        """
        初始化分析处理错误
        
        Args:
            message: 错误消息
            detail: 详细错误信息
            analysis_type: 出错的分析类型（tokenization/pos_tagging/keywords等）
        """
        self.analysis_type = analysis_type
        super().__init__(
            message=message,
            detail=detail,
            code=ResponseCode.ANALYSIS_ERROR
        )


class ParamValidationError(TextAnalyzerError):
    """
    参数校验错误
    
    当输入参数不符合要求时抛出，包括：
    - 必填参数缺失
    - 参数类型错误
    - 参数取值超出范围
    """
    
    def __init__(self, message: str, param_name: str = None, detail: str = None):
        """
        初始化参数校验错误
        
        Args:
            message: 错误消息
            param_name: 出错的参数名
            detail: 详细错误信息
        """
        self.param_name = param_name
        super().__init__(
            message=message,
            detail=detail,
            code=ResponseCode.PARAM_FAIL
        )


class ResMsg:
    """
    标准响应结构封装
    
    返回结构格式:
    {
        "code": 200,
        "msg": "请求成功",
        "data": {...}
    }
    """
    
    def __init__(self, data=None, code=ResponseCode.SUCCESS, msg=ResponseMessage.SUCCESS):
        """
        初始化响应对象
        
        Args:
            data: 响应数据
            code: 状态码
            msg: 响应消息
        """
        self._data = data
        self._msg = msg
        self._code = code

    def update(self, code=None, data=None, msg=None):
        """
        更新响应内容
        
        Args:
            code: 新的状态码
            data: 新的数据
            msg: 新的消息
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
            包含 code, msg, data 的字典
        """
        body = self.__dict__.copy()

        # 标准输出字段格式
        body["data"] = body.pop("_data")
        body["msg"] = body.pop("_msg")
        body["code"] = body.pop("_code")

        return body
