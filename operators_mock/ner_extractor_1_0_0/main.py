# -*- coding: utf-8 -*-
"""
NER Extractor 算子主入口

提供统一的 run() 函数作为算子入口点，
包含完整的参数校验和错误捕获，不向外部抛出错误。
"""

import json
from typing import Dict, Any, List

from log import logger
from response import (
    ResMsg, ResponseCode, ResponseMessage,
    NERError, ParamValidationError, LLMServiceError, EntityParseError
)
from core import extract_entities, DEFAULT_ENTITY_TYPES


def _validate_params(inputs: Dict[str, Any]) -> None:
    """
    校验输入参数
    
    Args:
        inputs: 输入参数字典
        
    Raises:
        ParamValidationError: 参数校验失败
    """
    # 校验必填参数 text
    text = inputs.get("text")
    if text is None or (isinstance(text, str) and not text.strip()):
        raise ParamValidationError("text", "必填参数，待抽取的文本内容不能为空")
    
    if not isinstance(text, str):
        raise ParamValidationError("text", f"类型错误，期望 string，实际为 {type(text).__name__}")
    
    # 校验必填参数 llm_service
    llm_service = inputs.get("llm_service")
    if not llm_service:
        raise ParamValidationError("llm_service", "必填参数，LLM服务配置不能为空")
    
    if not isinstance(llm_service, dict):
        raise ParamValidationError("llm_service", f"类型错误，期望 object，实际为 {type(llm_service).__name__}")
    
    # 校验 llm_service 内部必填字段
    if not llm_service.get("base_url"):
        raise ParamValidationError("llm_service.base_url", "LLM 服务地址不能为空")
    
    if not llm_service.get("api_key"):
        raise ParamValidationError("llm_service.api_key", "API 密钥不能为空")
    
    model_name = llm_service.get("model_name") or llm_service.get("model")
    if not model_name:
        raise ParamValidationError("llm_service.model_name", "模型名称不能为空")
    
    # 校验可选参数 entity_types
    entity_types = inputs.get("entity_types")
    if entity_types is not None:
        if not isinstance(entity_types, list):
            raise ParamValidationError("entity_types", f"类型错误，期望 array，实际为 {type(entity_types).__name__}")
        for item in entity_types:
            if not isinstance(item, (str, dict)):
                raise ParamValidationError("entity_types", "数组元素类型错误")
    
    # 校验可选参数 custom_entities
    custom_entities = inputs.get("custom_entities")
    if custom_entities is not None:
        if not isinstance(custom_entities, list):
            raise ParamValidationError("custom_entities", f"类型错误，期望 array，实际为 {type(custom_entities).__name__}")
        for idx, item in enumerate(custom_entities):
            if not isinstance(item, dict):
                raise ParamValidationError(f"custom_entities[{idx}]", "元素必须为对象类型")
            if not item.get("type_id"):
                raise ParamValidationError(f"custom_entities[{idx}].type_id", "自定义实体类型标识不能为空")
            if not item.get("type_name"):
                raise ParamValidationError(f"custom_entities[{idx}].type_name", "自定义实体类型名称不能为空")
    
    # 校验 context_window 范围
    context_window = inputs.get("context_window")
    if context_window is not None:
        if not isinstance(context_window, int):
            raise ParamValidationError("context_window", f"类型错误，期望 integer，实际为 {type(context_window).__name__}")
        if context_window < 5 or context_window > 50:
            raise ParamValidationError("context_window", f"取值范围错误，应在 5-50 之间，实际为 {context_window}")


def _extract_entity_type_values(entity_types: List) -> List[str]:
    """
    从 entity_types 参数中提取实体类型值
    
    支持两种格式：
    - 简单字符串列表: ["PER", "ORG"]
    - 对象列表: [{"type": "PER"}, {"type": "ORG"}]
    
    Args:
        entity_types: 输入的实体类型列表
        
    Returns:
        实体类型标识列表
    """
    if not entity_types:
        return DEFAULT_ENTITY_TYPES
    
    result = []
    for item in entity_types:
        if isinstance(item, str):
            result.append(item)
        elif isinstance(item, dict):
            type_value = item.get("type") or item.get("value") or item.get("type_id")
            if type_value:
                result.append(type_value)
    
    return result if result else DEFAULT_ENTITY_TYPES


def run(inputs: Dict[str, Any]) -> Dict[str, Any]:
    """
    NER Extractor 算子统一入口
    
    从文本中抽取命名实体，支持预定义和自定义实体类型。
    
    Args:
        inputs: 输入参数字典，包含：
            - text (str, 必填): 待抽取的文本内容
            - entity_types (array, 选填): 需要识别的实体类型列表
            - custom_entities (array, 选填): 自定义业务实体配置
            - return_positions (bool, 选填): 是否返回位置信息，默认 True
            - return_frequency (bool, 选填): 是否返回频次，默认 True
            - return_context (bool, 选填): 是否返回上下文，默认 False
            - context_window (int, 选填): 上下文窗口大小，默认 20
            - llm_service (object, 必填): LLM 服务配置
    
    Returns:
        标准响应格式:
        {
            "code": 200,
            "msg": "请求成功",
            "data": {
                "entities": [...],
                "entity_summary": {...}
            }
        }
    """
    resp = ResMsg()
    
    try:
        # 参数校验
        _validate_params(inputs)
        
        # 提取参数
        text = inputs.get("text", "").strip()
        llm_service = inputs.get("llm_service", {})
        
        # 处理 entity_types，支持多种输入格式
        raw_entity_types = inputs.get("entity_types")
        entity_types = _extract_entity_type_values(raw_entity_types)
        
        custom_entities = inputs.get("custom_entities") or []
        return_positions = inputs.get("return_positions", True)
        return_frequency = inputs.get("return_frequency", True)
        return_context = inputs.get("return_context", False)
        context_window = inputs.get("context_window", 20)
        
        # 确保布尔值类型
        if isinstance(return_positions, str):
            return_positions = return_positions.lower() == "true"
        if isinstance(return_frequency, str):
            return_frequency = return_frequency.lower() == "true"
        if isinstance(return_context, str):
            return_context = return_context.lower() == "true"
        
        logger.info(f"NER Extractor 开始处理，文本长度: {len(text)}")
        
        # 调用核心逻辑
        result = extract_entities(
            text=text,
            llm_service=llm_service,
            entity_types=entity_types,
            custom_entities=custom_entities,
            return_positions=return_positions,
            return_frequency=return_frequency,
            return_context=return_context,
            context_window=context_window
        )
        
        resp.update(
            code=ResponseCode.SUCCESS,
            msg=ResponseMessage.SUCCESS,
            data=result
        )
        
        logger.info(f"NER Extractor 处理完成，识别实体数: {len(result.get('entities', []))}")
        
    except ParamValidationError as e:
        logger.warning(f"参数校验失败: {e}")
        resp.update(
            code=ResponseCode.PARAM_FAIL,
            msg=f"{ResponseMessage.PARAM_FAIL}: {str(e)}",
            data={"entities": [], "entity_summary": {}}
        )
        
    except LLMServiceError as e:
        logger.error(f"LLM 服务调用失败: {e}")
        resp.update(
            code=ResponseCode.BUSINESS_FAIL,
            msg=f"{ResponseMessage.BUSINESS_FAIL}: {str(e)}",
            data={"entities": [], "entity_summary": {}}
        )
        
    except EntityParseError as e:
        logger.error(f"实体解析失败: {e}")
        resp.update(
            code=ResponseCode.BUSINESS_FAIL,
            msg=f"{ResponseMessage.BUSINESS_FAIL}: {str(e)}",
            data={"entities": [], "entity_summary": {}}
        )
        
    except NERError as e:
        logger.error(f"NER 处理错误: {e}")
        resp.update(
            code=ResponseCode.BUSINESS_FAIL,
            msg=f"{ResponseMessage.BUSINESS_FAIL}: {str(e)}",
            data={"entities": [], "entity_summary": {}}
        )
        
    except Exception as e:
        logger.exception(f"未预期的异常: {e}")
        resp.update(
            code=ResponseCode.BUSINESS_FAIL,
            msg=f"{ResponseMessage.BUSINESS_FAIL}: 系统内部错误 - {type(e).__name__}: {str(e)}",
            data={"entities": [], "entity_summary": {}}
        )
    
    return resp.data


if __name__ == "__main__":
    # 测试用例
    demo_input = {
        # "text": "2024年第三季度，浦发银行上海分行的张经理负责处理了一笔500万元的企业贷款申请，涉及固定资产抵押。该笔贷款已于2024年10月15日完成审批。",
        "text": "2025年上海分行的总营业收入是多少",
        "entity_types": [
            {"type": "PER"},
            {"type": "ORG"},
            {"type": "LOC"},
            {"type": "TIME"},
            {"type": "MONEY"},
            {"type": "KPI"}
        ],
        "custom_entities": [
            {
                "type_id": "ASSET",
                "type_name": "资产类型",
                "examples": ["固定资产", "流动资产", "无形资产"],
                "description": "企业资产分类"
            }
        ],
        "return_positions": True,
        "return_frequency": True,
        "return_context": True,
        "context_window": 20,
        "llm_service": {
            "base_url": "https://api.siliconflow.cn/v1/chat/completions",
            "api_key": "sk-piejpyvjrgkgqvfyggniqrfvdgicejhubzqxqhfezopbdyxm",
            "model_name": "Qwen/Qwen3-14B",
        }
    }
    
    result = run(demo_input)
    print(json.dumps(result, ensure_ascii=False, indent=2))
