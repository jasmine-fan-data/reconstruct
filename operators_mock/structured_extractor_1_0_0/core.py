# -*- coding: utf-8 -*-

from __future__ import annotations

import json
import re
from typing import Any, Dict, List, Optional, Tuple

import requests

from log import logger
from response import LLMServiceError, ResultParseError



SUPPORTED_FIELD_TYPES = {"string", "integer", "float", "boolean", "array"}
SUPPORTED_EXTRACTION_MODES = {"strict", "infer"}


def build_system_prompt(schema: List[Dict[str, Any]], extraction_mode: str) -> str:
    """根据 schema 和提取模式生成系统提示词。

    Args:
        schema: 字段定义列表
        extraction_mode: strict 或 infer

    Returns:
        系统提示词字符串
    """
    mode_desc = (
        "strict（严格提取，未找到的字段值设为 null，不要猜测）"
        if extraction_mode == "strict"
        else "infer（允许根据上下文合理推断，仍需尽量依据证据）"
    )
    schema_json = json.dumps(schema, ensure_ascii=False, indent=2)
    return (
        "你是一个结构化信息提取助手。请从用户提供的内容中提取以下字段，以 JSON 格式返回。\n\n"
        f"提取模式：{mode_desc}\n\n"
        "字段定义：\n"
        f"{schema_json}\n\n"
        "要求：\n"
        "1. 仅返回 JSON 对象，不要有任何其他文字\n"
        "2. 字段名称必须与定义完全一致\n"
        "3. 值的类型须与 field_type 匹配\n"
        "4. array 类型返回 JSON 数组；其他类型返回对应标量值\n"
        "5. 若字段未找到，返回 null\n"
    )


def build_messages(
    content: str,
    images: List[Dict[str, Any]],
    schema: List[Dict[str, Any]],
    extraction_mode: str,
    system_prompt_override: str,
) -> List[Dict[str, Any]]:
    """构建 LLM messages，支持纯文本与多模态两种格式。"""
    system_prompt = system_prompt_override.strip() if system_prompt_override else build_system_prompt(schema, extraction_mode)

    user_text = (content or "").strip()
    if not user_text and not images:
        user_text = ""

    if images:
        user_content: List[Dict[str, Any]] = []
        if user_text:
            user_content.append({"type": "text", "text": user_text})
        else:
            user_content.append({"type": "text", "text": "请根据图片内容按字段定义提取信息，并仅返回 JSON。"})

        for item in images:
            url = ""
            if isinstance(item, dict):
                url = str(item.get("image_url") or "").strip()
            if not url:
                continue
            user_content.append({"type": "image_url", "image_url": {"url": url}})

        return [{"role": "system", "content": system_prompt}, {"role": "user", "content": user_content}]

    return [{"role": "system", "content": system_prompt}, {"role": "user", "content": user_text}]


def request_llm(
    llm_service: Dict[str, Any],
    messages: List[Dict[str, Any]],
    stream: bool = False,
    temperature: Optional[float] = None,
    extra: Optional[Dict[str, Any]] = None,
    retry_times: int = 3,
) -> Dict[str, Any]:
    """调用 LLM Chat Completions API（OpenAI 兼容格式）。

    Args:
        llm_service: base_url/api_key/model_name
        messages: chat messages
        stream: 是否流式
        temperature: 温度
        extra: 额外 payload 字段

    Returns:
        响应 JSON
    """
    base = str(llm_service.get("base_url") or "").strip()
    api_key = str(llm_service.get("api_key") or "").strip()
    model = str(llm_service.get("model_name") or llm_service.get("model") or "").strip()
    if not base or not api_key or not model:
        raise LLMServiceError(
            message="缺少 llm_service 配置项",
            detail="base_url、api_key、model_name 必填",
        )

    url = base.rstrip("/")
    if retry_times is None or retry_times <= 0:
        retry_times = 1
    payload: Dict[str, Any] = {"model": model, "messages": messages, "stream": stream}
    if temperature is not None:
        payload["temperature"] = temperature
    if extra:
        payload.update(extra)

    safe_payload = {"model": model, "stream": stream, "has_images": _messages_has_images(messages)}
    logger.info(f"structured_extractor LLM request ===> url: {url}, payload: {safe_payload}, retry_times={retry_times}")

    last_error: Optional[Exception] = None
    for attempt in range(1, retry_times + 1):
        try:
            r = requests.post(
                url,
                headers={"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"},
                json=payload,
                timeout=120,
            )
        except Exception as exc:
            last_error = LLMServiceError(message="LLM服务调用失败", detail=str(exc))
            logger.warning(f"structured_extractor LLM request exception on attempt {attempt}/{retry_times}: {exc}")
            if attempt == retry_times:
                raise last_error
            continue

        if r.status_code != 200:
            last_error = LLMServiceError(
                message="LLM服务返回非 200",
                detail=r.text,
                status_code=r.status_code,
            )
            logger.warning(
                "structured_extractor LLM non-200 response on attempt "
                f"{attempt}/{retry_times}: status={r.status_code}"
            )
            if attempt == retry_times:
                raise last_error
            continue

        try:
            return r.json()
        except Exception as exc:
            last_error = LLMServiceError(
                message="LLM服务响应非 JSON",
                detail=str(exc),
                status_code=r.status_code,
            )
            logger.warning(
                "structured_extractor LLM invalid JSON response on attempt "
                f"{attempt}/{retry_times}: {exc}"
            )
            if attempt == retry_times:
                raise last_error
            continue

    # 理论上不会走到这里，如果到了这里，抛出最后一次错误或一个兜底错误
    if last_error is not None:
        raise last_error
    raise LLMServiceError(message="LLM服务调用失败", detail="未知错误")


def _messages_has_images(messages: List[Dict[str, Any]]) -> bool:
    for m in messages:
        content = m.get("content")
        if isinstance(content, list):
            for part in content:
                if isinstance(part, dict) and part.get("type") == "image_url":
                    return True
    return False


def _extract_json_text(llm_output: str) -> str:
    text = (llm_output or "").strip()
    if not text:
        raise ResultParseError(message="提取结果为空", detail="LLM 返回空内容")

    # Prefer fenced ```json ... ``` blocks
    m = re.search(r"```json\s*([\s\S]*?)\s*```", text, flags=re.IGNORECASE)
    if m:
        return m.group(1).strip()

    m = re.search(r"```\s*([\s\S]*?)\s*```", text)
    if m:
        return m.group(1).strip()

    # Fallback: try to locate the first JSON object
    start = text.find("{")
    end = text.rfind("}")
    if start != -1 and end != -1 and end > start:
        return text[start : end + 1].strip()

    return text


def _coerce_value(field_type: str, value: Any) -> Any:
    if value is None:
        return None

    if field_type == "string":
        if isinstance(value, str):
            return value
        return json.dumps(value, ensure_ascii=False) if isinstance(value, (dict, list)) else str(value)

    if field_type == "integer":
        if isinstance(value, bool):
            return int(value)
        if isinstance(value, int):
            return value
        if isinstance(value, float) and value.is_integer():
            return int(value)
        if isinstance(value, str):
            s = value.strip()
            if not s:
                return None
            return int(float(s))
        raise ValueError(f"无法转换为 integer: {type(value)}")

    if field_type == "float":
        if isinstance(value, bool):
            return float(int(value))
        if isinstance(value, (int, float)):
            return float(value)
        if isinstance(value, str):
            s = value.strip()
            if not s:
                return None
            return float(s)
        raise ValueError(f"无法转换为 float: {type(value)}")

    if field_type == "boolean":
        if isinstance(value, bool):
            return value
        if isinstance(value, (int, float)):
            return bool(value)
        if isinstance(value, str):
            s = value.strip().lower()
            if s in {"true", "yes", "y", "1"}:
                return True
            if s in {"false", "no", "n", "0"}:
                return False
            return None
        return None

    if field_type == "array":
        if isinstance(value, list):
            return value
        if isinstance(value, str):
            s = value.strip()
            if not s:
                return []
            # Try JSON array string first
            if s.startswith("[") and s.endswith("]"):
                try:
                    parsed = json.loads(s)
                    return parsed if isinstance(parsed, list) else [parsed]
                except Exception:
                    pass
            # Fallback: split by comma/Chinese comma
            parts = [p.strip() for p in re.split(r"[,，]", s) if p.strip()]
            return parts
        # Fallback: wrap scalar
        return [value]

    return value


def parse_extraction_result(llm_output: str, schema: List[Dict[str, Any]]) -> Tuple[List[Dict[str, Any]], Dict[str, Any]]:
    """解析 LLM 输出并按 schema 转为结构化结果。"""
    raw_json_text = _extract_json_text(llm_output)
    try:
        parsed = json.loads(raw_json_text)
    except Exception as exc:
        raise ResultParseError(message="提取结果不是合法 JSON", detail=str(exc)) from exc

    if not isinstance(parsed, dict):
        raise ResultParseError(message="提取结果不是 JSON 对象", detail=f"got {type(parsed)}")

    extracted_dict: Dict[str, Any] = {}
    extracted_fields: List[Dict[str, Any]] = []

    for field in schema:
        field_name = str(field.get("field_name") or "").strip()
        field_type = str(field.get("field_type") or "string").strip()
        required = field.get("required")

        if not field_name:
            continue
        if field_type not in SUPPORTED_FIELD_TYPES:
            field_type = "string"

        value = parsed.get(field_name, None)
        found = field_name in parsed and value is not None

        if value is None and (str(required).lower() == "true" or required is True):
            found = False

        try:
            coerced = _coerce_value(field_type, value)
        except Exception as exc:
            # 类型不匹配时，strict 模式下转为 null，infer 模式下尽量字符串化
            logger.warning(f"field coerce failed: {field_name} ({field_type}), value={value}, err={exc}")
            coerced = None
            found = False

        extracted_dict[field_name] = coerced
        extracted_fields.append(
            {
                "field_name": field_name,
                "value": "" if coerced is None else json.dumps(coerced, ensure_ascii=False) if isinstance(coerced, (dict, list)) else str(coerced),
                "found": "true" if found else "false",
            }
        )

    return extracted_fields, extracted_dict


def extract_structured(
    llm_service: Dict[str, Any],
    content: str,
    images: List[Dict[str, Any]],
    schema: List[Dict[str, Any]],
    extraction_mode: str,
    system_prompt_override: str,
) -> Dict[str, Any]:
    """主入口：调用 LLM 并返回标准 data 结构。"""
    messages = build_messages(
        content=content,
        images=images,
        schema=schema,
        extraction_mode=extraction_mode,
        system_prompt_override=system_prompt_override,
    )

    resp_json = request_llm(
        llm_service=llm_service,
        messages=messages,
        stream=False,
        temperature=0,
        retry_times=3,
    )
    try:
        llm_output = resp_json["choices"][0]["message"]["content"]
    except Exception as exc:
        raise LLMServiceError(message="LLM响应格式异常", detail=str(exc)) from exc

    extracted_fields, extracted_dict = parse_extraction_result(llm_output=llm_output, schema=schema)
    return {
        "extracted_fields": extracted_fields,
        "extracted_json": json.dumps(extracted_dict, ensure_ascii=False),
    }

