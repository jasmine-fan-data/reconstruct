# -*- coding: utf-8 -*-
"""
Text Analyzer 算子主入口

提供 run() 函数作为算子统一入口，处理参数校验和错误封装。
算子不向外部抛出异常，所有错误通过状态码和 msg 返回。
"""

import json
from typing import Dict, Any, List

from log import logger
from response import (
    ResMsg,
    ResponseCode,
    ResponseMessage,
    TextAnalyzerError,
    LLMServiceError,
    AnalysisError,
    ParamValidationError,
)
from core import analyze_text


# 支持的分析类型
VALID_ANALYSIS_TYPES = {
    "tokenization",  # 分词
    "pos_tagging",  # 词性标注
    "keywords",  # 关键词提取
    "topic",  # 主题识别
    "intent",  # 意图识别
    "sentiment",  # 情感分析
    "risk",  # 风险分析
}

# 需要 LLM 的分析类型
LLM_REQUIRED_TYPES = {"keywords", "topic", "intent", "sentiment", "risk"}


def validate_params(inputs: Dict[str, Any]) -> None:
    """
    校验输入参数

    Args:
        inputs: 输入参数字典

    Raises:
        ParamValidationError: 参数校验失败
    """
    # 校验 text 参数
    text = inputs.get("text")
    if not text:
        raise ParamValidationError(message="参数校验失败", param_name="text", detail="text 不能为空")
    if not isinstance(text, str):
        raise ParamValidationError(message="参数校验失败", param_name="text", detail="text 必须是字符串类型")

    # 校验 analysis_types 参数
    analysis_types = inputs.get("analysis_types")
    if not analysis_types:
        raise ParamValidationError(
            message="参数校验失败", param_name="analysis_types", detail="analysis_types 不能为空"
        )
    if not isinstance(analysis_types, list):
        raise ParamValidationError(
            message="参数校验失败", param_name="analysis_types", detail="analysis_types 必须是数组类型"
        )

    # 提取分析类型值（支持 [{"type": "xxx"}] 或 ["xxx"] 格式）
    extracted_types = []
    for item in analysis_types:
        if isinstance(item, dict):
            type_value = item.get("type") or item.get("value")
            if type_value:
                extracted_types.append(type_value)
        elif isinstance(item, str):
            extracted_types.append(item)

    if not extracted_types:
        raise ParamValidationError(
            message="参数校验失败", param_name="analysis_types", detail="analysis_types 中没有有效的分析类型"
        )

    # 校验分析类型是否有效
    invalid_types = set(extracted_types) - VALID_ANALYSIS_TYPES
    if invalid_types:
        raise ParamValidationError(
            message="参数校验失败",
            param_name="analysis_types",
            detail=f"无效的分析类型: {invalid_types}，有效类型: {VALID_ANALYSIS_TYPES}",
        )

    # 校验 topic_options 参数
    topic_options = inputs.get("topic_options")
    if topic_options:
        if not isinstance(topic_options, list):
            raise ParamValidationError(
                message="参数校验失败", param_name="topic_options", detail="topic_options 必须是数组类型"
            )
        for i, item in enumerate(topic_options):
            if not isinstance(item, dict):
                raise ParamValidationError(
                    message="参数校验失败",
                    param_name=f"topic_options[{i}]",
                    detail="topic_options 的元素必须是对象类型",
                )
            if not item.get("option"):
                raise ParamValidationError(
                    message="参数校验失败",
                    param_name=f"topic_options[{i}]",
                    detail="topic_options 的元素必须包含 option 字段",
                )

    # 校验 intent_options 参数
    intent_options = inputs.get("intent_options")
    if intent_options:
        if not isinstance(intent_options, list):
            raise ParamValidationError(
                message="参数校验失败", param_name="intent_options", detail="intent_options 必须是数组类型"
            )
        for i, item in enumerate(intent_options):
            if not isinstance(item, dict):
                raise ParamValidationError(
                    message="参数校验失败",
                    param_name=f"intent_options[{i}]",
                    detail="intent_options 的元素必须是对象类型",
                )
            if not item.get("option"):
                raise ParamValidationError(
                    message="参数校验失败",
                    param_name=f"intent_options[{i}]",
                    detail="intent_options 的元素必须包含 option 字段",
                )

    # 如果需要 LLM，校验 llm_service 参数
    needs_llm = bool(set(extracted_types) & LLM_REQUIRED_TYPES)
    if needs_llm:
        llm_service = inputs.get("llm_service")
        if not llm_service:
            raise ParamValidationError(
                message="参数校验失败",
                param_name="llm_service",
                detail=f"分析类型 {set(extracted_types) & LLM_REQUIRED_TYPES} 需要配置 llm_service",
            )
        if not isinstance(llm_service, dict):
            raise ParamValidationError(
                message="参数校验失败", param_name="llm_service", detail="llm_service 必须是对象类型"
            )

        # 校验 llm_service 必填字段
        required_fields = ["base_url", "api_key", "model_name"]
        for field in required_fields:
            if not llm_service.get(field):
                raise ParamValidationError(
                    message="参数校验失败", param_name=f"llm_service.{field}", detail=f"llm_service.{field} 不能为空"
                )

    # 校验 top_k_keywords 参数
    top_k_keywords = inputs.get("top_k_keywords", 10)
    if not isinstance(top_k_keywords, int):
        try:
            top_k_keywords = int(top_k_keywords)
        except (ValueError, TypeError):
            raise ParamValidationError(
                message="参数校验失败", param_name="top_k_keywords", detail="top_k_keywords 必须是整数类型"
            )
    if top_k_keywords < 1 or top_k_keywords > 50:
        raise ParamValidationError(
            message="参数校验失败", param_name="top_k_keywords", detail="top_k_keywords 取值范围为 1-50"
        )


def extract_analysis_types(analysis_types: List[Any]) -> List[str]:
    """
    从输入参数中提取分析类型列表

    支持两种格式：
    - [{"type": "tokenization"}, {"type": "keywords"}]
    - ["tokenization", "keywords"]

    Args:
        analysis_types: 原始分析类型参数

    Returns:
        分析类型字符串列表
    """
    extracted = []
    for item in analysis_types:
        if isinstance(item, dict):
            type_value = item.get("type") or item.get("value")
            if type_value:
                extracted.append(type_value)
        elif isinstance(item, str):
            extracted.append(item)
    return extracted


def extract_options(options: List[Any]) -> List[str]:
    """
    从输入参数中提取选项列表

    Args:
        options: 原始选项参数 (必须为 dict 列表)

    Returns:
        选项字符串列表
    """
    if not options:
        return []

    extracted = []
    for item in options:
        if isinstance(item, dict):
            value = item.get("option")
            if value:
                extracted.append(value)
            else:
                # 兼容可能得旧数据，虽然 validate_params 会拦截，但为了鲁棒性，尝试其他 key
                # 但根据严格要求，这里应该主要关注 'option'
                value = item.get("value") or item.get("label")
                if value:
                    extracted.append(value)
    return extracted


def run(inputs: Dict[str, Any]) -> Dict[str, Any]:
    """
    文本分析算子对外统一入口

    对文本进行深层语言学与语义分析，支持分词、词性标注、关键词提取、
    主题识别、意图识别、情感分析和风险分析。

    Args:
        inputs: 输入参数字典，包含：
            - text (str, 必填): 待分析的文本内容
            - analysis_types (array, 必填): 分析类型列表
            - top_k_keywords (int, 可选): 关键词提取数量，默认 10
            - topic_options (array, 可选): 主题候选列表
            - intent_options (array, 可选): 意图候选列表
            - llm_service (object, 条件必填): LLM 服务配置

    Returns:
        标准响应结构:
        {
            "code": 200,
            "msg": "请求成功",
            "data": {
                "tokens": [...],      # 分词结果（如果请求了 tokenization）
                "pos_tags": [...],    # 词性标注（如果请求了 pos_tagging）
                "keywords": [...],    # 关键词（如果请求了 keywords）
                "topic": {...},       # 主题（如果请求了 topic）
                "intent": {...},      # 意图（如果请求了 intent）
                "sentiment": {...},   # 情感（如果请求了 sentiment）
                "risk": {...}         # 风险（如果请求了 risk）
            }
        }
    """
    resp = ResMsg()

    try:
        logger.info("文本分析算子开始执行")

        # 参数校验
        validate_params(inputs)

        # 提取参数
        text = inputs.get("text")
        analysis_types = extract_analysis_types(inputs.get("analysis_types", []))
        top_k_keywords = inputs.get("top_k_keywords", 10)
        topic_options = extract_options(inputs.get("topic_options", []))
        intent_options = extract_options(inputs.get("intent_options", []))
        llm_service = inputs.get("llm_service")

        # 确保 top_k_keywords 是整数
        if not isinstance(top_k_keywords, int):
            top_k_keywords = int(top_k_keywords)

        logger.info(f"分析类型: {analysis_types}, 文本长度: {len(text)}")

        # 执行分析
        result = analyze_text(
            text=text,
            analysis_types=analysis_types,
            llm_service=llm_service,
            top_k_keywords=top_k_keywords,
            topic_options=topic_options,
            intent_options=intent_options,
        )

        resp.update(code=ResponseCode.SUCCESS, msg=ResponseMessage.SUCCESS, data=result)

        logger.info("文本分析算子执行成功")
        return resp.data

    except ParamValidationError as e:
        logger.warning(f"参数校验失败: {str(e)}")
        resp.update(code=ResponseCode.PARAM_FAIL, msg=f"{ResponseMessage.PARAM_FAIL}: {str(e)}", data={})
        return resp.data

    except LLMServiceError as e:
        logger.error(f"LLM 服务调用失败: {str(e)}")
        resp.update(code=ResponseCode.LLM_SERVICE_ERROR, msg=f"{ResponseMessage.LLM_SERVICE_ERROR}: {str(e)}", data={})
        return resp.data

    except AnalysisError as e:
        logger.error(f"分析处理失败: {str(e)}")
        resp.update(code=ResponseCode.ANALYSIS_ERROR, msg=f"{ResponseMessage.ANALYSIS_ERROR}: {str(e)}", data={})
        return resp.data

    except TextAnalyzerError as e:
        logger.error(f"业务处理失败: {str(e)}")
        resp.update(code=e.code, msg=f"{ResponseMessage.BUSINESS_FAIL}: {str(e)}", data={})
        return resp.data

    except Exception as e:
        logger.exception("未知异常")
        resp.update(code=ResponseCode.BUSINESS_FAIL, msg=f"{ResponseMessage.BUSINESS_FAIL}: {str(e)}", data={})
        return resp.data


if __name__ == "__main__":
    # 测试用例
    demo_input = {
        "text": "我想了解一下你们银行的信用卡分期手续费是怎么计算的，最近有什么优惠活动吗？",
        "analysis_types": [
            {"type": "tokenization"},
            {"type": "pos_tagging"},
            {"type": "keywords"},
            {"type": "topic"},
            {"type": "intent"},
            {"type": "sentiment"},
        ],
        "top_k_keywords": 5,
        "topic_options": [
            {"option": "信用卡业务"},
            {"option": "贷款业务"},
            {"option": "理财产品"},
            {"option": "账户管理"},
            {"option": "其他"},
        ],
        "intent_options": [
            {"option": "查询信息"},
            {"option": "办理业务"},
            {"option": "投诉建议"},
            {"option": "咨询问题"},
        ],
        "llm_service": {
            "base_url": "https://api.siliconflow.cn/v1/chat/completions",
            "api_key": "sk-piejpyvjrgkgqvfyggniqrfvdgicejhubzqxqhfezopbdyxm",
            "model_name": "Qwen/Qwen3-14B",
        },
    }

    result = run(demo_input)
    print(json.dumps(result, ensure_ascii=False, indent=2))
