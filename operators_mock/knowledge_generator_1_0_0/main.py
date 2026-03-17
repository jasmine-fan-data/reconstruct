# -*- coding: utf-8 -*-

from __future__ import annotations

import json
from typing import Any, Dict

from core import LLM_REQUIRED_STRATEGIES, SUPPORTED_STRATEGIES, generate_knowledge
from log import logger
from response import (
    EmptyResultError,
    KnowledgeGeneratorError,
    LLMServiceError,
    ParamValidationError,
    ResponseCode,
    ResponseMessage,
    ResMsg,
    ResultParseError,
    TextSplitError,
)
from text_cutter import DEFAULT_FILE_NAME


MAX_RAW_TEXT_LENGTH = 50000


def _validate_positive_integer(value: Any, param_name: str) -> int:
    if isinstance(value, bool) or not isinstance(value, int) or value <= 0:
        raise ParamValidationError(ResponseMessage.PARAM_FAIL, param_name=param_name, detail="必须是大于 0 的整数")
    return value


def _validate_boolean(value: Any, param_name: str, default: bool) -> bool:
    if value is None:
        return default
    if not isinstance(value, bool):
        raise ParamValidationError(ResponseMessage.PARAM_FAIL, param_name=param_name, detail="必须是布尔类型")
    return value


def _validate_file_name(value: Any) -> str:
    return str(value or "").strip() or DEFAULT_FILE_NAME


def _validate_llm_service(llm_service: Any, extract_strategy: str) -> Dict[str, Any]:
    if extract_strategy not in LLM_REQUIRED_STRATEGIES:
        return llm_service if isinstance(llm_service, dict) else {}

    if not llm_service:
        raise ParamValidationError(
            ResponseMessage.PARAM_FAIL,
            param_name="llm_service",
            detail=f"{extract_strategy} 策略下不能为空",
        )
    if not isinstance(llm_service, dict):
        raise ParamValidationError(ResponseMessage.PARAM_FAIL, param_name="llm_service", detail="必须是对象类型")

    for field in ("base_url", "api_key", "model_name"):
        if not str(llm_service.get(field) or "").strip():
            raise ParamValidationError(ResponseMessage.PARAM_FAIL, param_name=f"llm_service.{field}", detail="不能为空")
    return llm_service


def _validate(inputs: Dict[str, Any]) -> Dict[str, Any]:
    raw_text = str(inputs.get("raw_text") or "").strip()
    file_name = _validate_file_name(inputs.get("file_name"))
    extract_strategy = str(inputs.get("extract_strategy") or "").strip()
    max_corpus_size = _validate_positive_integer(inputs.get("max_corpus_size"), "max_corpus_size")
    max_content_size = _validate_positive_integer(inputs.get("max_content_size"), "max_content_size")
    raw_prompt = inputs.get("custom_prompt")
    custom_prompt = "" if raw_prompt is None else str(raw_prompt).strip()
    deduplicate = _validate_boolean(inputs.get("deduplicate"), "deduplicate", default=True)

    if not raw_text:
        raise ParamValidationError(ResponseMessage.PARAM_FAIL, param_name="raw_text", detail="不能为空")
    if len(raw_text) > MAX_RAW_TEXT_LENGTH:
        raise ParamValidationError(
            ResponseMessage.PARAM_FAIL,
            param_name="raw_text",
            detail=f"长度超限，当前 {len(raw_text)}，上限 {MAX_RAW_TEXT_LENGTH}",
        )
    if extract_strategy not in SUPPORTED_STRATEGIES:
        raise ParamValidationError(
            ResponseMessage.PARAM_FAIL,
            param_name="extract_strategy",
            detail=f"仅支持 {sorted(SUPPORTED_STRATEGIES)}",
        )
    if max_content_size > max_corpus_size:
        raise ParamValidationError(
            ResponseMessage.PARAM_FAIL,
            param_name="max_content_size",
            detail="不能大于 max_corpus_size",
        )

    llm_service = _validate_llm_service(inputs.get("llm_service"), extract_strategy=extract_strategy)

    return {
        "raw_text": raw_text,
        "file_name": file_name,
        "extract_strategy": extract_strategy,
        "max_corpus_size": max_corpus_size,
        "max_content_size": max_content_size,
        "llm_service": llm_service,
        "custom_prompt": custom_prompt,
        "deduplicate": deduplicate,
    }


def run(inputs: Dict[str, Any]) -> Dict[str, Any]:
    """算子统一入口函数。"""
    resp = ResMsg(data={})

    try:
        validated_inputs = _validate(inputs)

        logger.info(
            "knowledge_generator 开始执行: "
            f"file_name={validated_inputs['file_name']}, text_len={len(validated_inputs['raw_text'])}, "
            f"strategy={validated_inputs['extract_strategy']}, "
            f"max_corpus_size={validated_inputs['max_corpus_size']}, "
            f"max_content_size={validated_inputs['max_content_size']}, "
            f"deduplicate={validated_inputs['deduplicate']}"
        )

        data = generate_knowledge(**validated_inputs)
        resp.update(code=ResponseCode.SUCCESS, msg=ResponseMessage.SUCCESS, data=data)
        return resp.data

    except ParamValidationError as exc:
        logger.warning(f"knowledge_generator 参数校验失败: {exc}")
        resp.update(code=ResponseCode.PARAM_FAIL, msg=f"{ResponseMessage.PARAM_FAIL}: {exc}", data={})
        return resp.data

    except LLMServiceError as exc:
        logger.error(f"knowledge_generator 大模型调用失败: {exc}")
        resp.update(code=ResponseCode.LLM_SERVICE_ERROR, msg=f"{ResponseMessage.LLM_SERVICE_ERROR}: {exc}", data={})
        return resp.data

    except ResultParseError as exc:
        logger.error(f"knowledge_generator 结果解析失败: {exc}")
        resp.update(code=ResponseCode.RESULT_PARSE_ERROR, msg=f"{ResponseMessage.RESULT_PARSE_ERROR}: {exc}", data={})
        return resp.data

    except TextSplitError as exc:
        logger.error(f"knowledge_generator 文本切分失败: {exc}")
        resp.update(code=ResponseCode.TEXT_SPLIT_ERROR, msg=f"{ResponseMessage.TEXT_SPLIT_ERROR}: {exc}", data={})
        return resp.data

    except EmptyResultError as exc:
        logger.warning(f"knowledge_generator 结果为空: {exc}")
        resp.update(code=ResponseCode.EMPTY_RESULT_ERROR, msg=f"{ResponseMessage.EMPTY_RESULT_ERROR}: {exc}", data={})
        return resp.data

    except KnowledgeGeneratorError as exc:
        logger.error(f"knowledge_generator 业务处理失败: {exc}")
        resp.update(code=exc.code, msg=f"{ResponseMessage.BUSINESS_FAIL}: {exc}", data={})
        return resp.data

    except Exception as exc:
        logger.exception("knowledge_generator 发生未知异常")
        resp.update(code=ResponseCode.BUSINESS_FAIL, msg=f"{ResponseMessage.BUSINESS_FAIL}: {exc}", data={})
        return resp.data


if __name__ == "__main__":
    sample_raw_text = """
第一章 总则
本制度用于规范知识点加工流程，确保长文本在进入检索和推理阶段之前已经完成稳定切分。
第一条 适用范围
本制度适用于金融问答、政策解读、制度检索等场景。对于包含多层标题、附件、条款和说明的长文档，应优先保留标题上下文。
第二条 处理要求
如果文本只按固定字符数切分，常常会把同一条业务规则拆散，导致知识点提取不稳定。因此，更合理的做法是优先按章节、条款、编号和句号切分，再在必要时退化为均等切分。
附件：术语说明
知识片段应尽量保持语义完整，并携带文件名和标题前缀，方便后续溯源。
""".strip()

    demo_cases = [
        {
            "case_name": "简单切分示例",
            "inputs": {
                "file_name": "知识加工制度示例.docx",
                "raw_text": sample_raw_text,
                "extract_strategy": "简单切分",
                "max_corpus_size": 120,
                "max_content_size": 50,
                "deduplicate": True,
            },
        },
        {
            "case_name": "摘要总结示例",
            "inputs": {
                "file_name": "知识加工制度示例.docx",
                "raw_text": sample_raw_text,
                "extract_strategy": "摘要总结",
                "max_corpus_size": 160,
                "max_content_size": 80,
                "custom_prompt": "",
                "deduplicate": True,
                "llm_service": {
                    "base_url": "https://api.siliconflow.cn/v1/chat/completions",
                    "api_key": "sk-piejpyvjrgkgqvfyggniqrfvdgicejhubzqxqhfezopbdyxm",
                    "model_name": "Qwen/Qwen3-14B",
                },
            },
        },
        {
            "case_name": "事实提取示例",
            "inputs": {
                "file_name": "知识加工制度示例.docx",
                "raw_text": sample_raw_text,
                "extract_strategy": "事实提取",
                "max_corpus_size": 150,
                "max_content_size": 60,
                "custom_prompt": "",
                "deduplicate": True,
                "llm_service": {
                    "base_url": "https://api.siliconflow.cn/v1/chat/completions",
                    "api_key": "sk-piejpyvjrgkgqvfyggniqrfvdgicejhubzqxqhfezopbdyxm",
                    "model_name": "Qwen/Qwen3-14B",
                },
            },
        },
    ]

    for case in demo_cases:
        print(f"\n===== {case['case_name']} =====")
        print(json.dumps(run(case["inputs"]), ensure_ascii=False, indent=2))
