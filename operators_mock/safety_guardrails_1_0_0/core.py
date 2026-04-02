# -*- coding: utf-8 -*-

from __future__ import annotations

import hashlib
import json
import re
from typing import Any, Dict

import requests

from actions import decide_action_and_result
from log import logger
from response import LLMServiceError, ParamValidationError
from rules import detect_injection_violations, detect_private_info_violations
from schemas import (
    ActionConfig,
    Decision,
    GuardrailConfig,
    InjectionDetectConfig,
    PerformanceConfig,
    PrivateInfoConfig,
    SensitiveWordsConfig,
)
from sensitive_words import detect_sensitive_word_violations


VALID_RULES = {"private_info", "sensitive_words", "injection_detect"}
VALID_ACTIONS = {"pass", "mask", "block", "review"}
VALID_SEVERITIES = {"low", "medium", "high"}
VALID_DETECTION_MODES = {"rule_only", "llm_only", "hybrid"}
VALID_MASK_STYLES = {"partial", "full"}


def _coerce_dict(value: Any) -> dict[str, Any]:
    """若输入为 dict 则原样返回，否则强制转换为空 dict。"""
    return value if isinstance(value, dict) else {}


def _coerce_string_list(value: Any) -> list[str]:
    """将类 list 配置字段规范化为去空白后的字符串列表。"""
    if not isinstance(value, list):
        return []
    result: list[str] = []
    for item in value:
        text = str(item).strip()
        if text:
            result.append(text)
    return result


def _coerce_dict_list(value: Any, key: str) -> list[str]:
    """将 [{"key": "value"}, ...] 格式的列表提取为字符串列表，同时兼容平铺字符串列表。"""
    if not isinstance(value, list):
        return []
    result: list[str] = []
    for item in value:
        if isinstance(item, dict):
            text = str(item.get(key, "")).strip()
        else:
            text = str(item).strip()
        if text:
            result.append(text)
    return result


def _coerce_bool(value: Any, default: bool) -> bool:
    """解析表单配置中常见的类布尔值。"""
    if value is None:
        return default
    if isinstance(value, bool):
        return value
    if isinstance(value, str):
        normalized = value.strip().lower()
        if normalized in {"true", "1", "yes", "y"}:
            return True
        if normalized in {"false", "0", "no", "n"}:
            return False
    return bool(value)


def _normalize_rules(value: Any) -> list[str]:
    """校验并去重启用的护栏规则列表。"""
    rules = _coerce_string_list(value)
    invalid = [item for item in rules if item not in VALID_RULES]
    if invalid:
        raise ParamValidationError(f"存在不支持的 guardrail_rules: {', '.join(sorted(set(invalid)))}")
    unique_rules: list[str] = []
    seen: set[str] = set()
    for item in rules:
        if item not in seen:
            unique_rules.append(item)
            seen.add(item)
    return unique_rules


def _normalize_action_config(value: Any) -> ActionConfig:
    """校验动作策略配置并补齐默认值。"""
    data = _coerce_dict(value)
    default_action = str(data.get("default_action", "block")).strip() or "block"
    on_llm_error = str(data.get("on_llm_error", "review")).strip() or "review"
    severity_threshold = str(data.get("severity_threshold", "medium")).strip() or "medium"

    if default_action not in VALID_ACTIONS:
        raise ParamValidationError(f"default_action 仅支持 {sorted(VALID_ACTIONS)}")
    if on_llm_error not in {"pass", "block", "review"}:
        raise ParamValidationError("on_llm_error 仅支持 pass、block、review")
    if severity_threshold not in VALID_SEVERITIES:
        raise ParamValidationError("severity_threshold 仅支持 low、medium、high")

    return ActionConfig(
        default_action=default_action,
        on_llm_error=on_llm_error,
        severity_threshold=severity_threshold,
    )


def _normalize_private_info_config(value: Any) -> PrivateInfoConfig:
    """校验隐私信息检测模式与脱敏策略配置。"""
    data = _coerce_dict(value)
    detection_mode = str(data.get("detection_mode", "hybrid")).strip() or "hybrid"
    mask_style = str(data.get("mask_style", "partial")).strip() or "partial"

    if detection_mode not in VALID_DETECTION_MODES:
        raise ParamValidationError("private_info_config.detection_mode 仅支持 rule_only、llm_only、hybrid")
    if mask_style not in VALID_MASK_STYLES:
        raise ParamValidationError("private_info_config.mask_style 仅支持 partial、full")

    return PrivateInfoConfig(detection_mode=detection_mode, mask_style=mask_style)


def _normalize_sensitive_words_config(value: Any) -> SensitiveWordsConfig:
    """规范化敏感词词典配置。"""
    data = _coerce_dict(value)
    builtin_enabled = _coerce_bool(data.get("builtin_dict_enabled"), True)
    custom_words = _coerce_dict_list(data.get("custom_words"), key="word")
    return SensitiveWordsConfig(
        builtin_dict_enabled=bool(builtin_enabled),
        custom_words=custom_words,
    )


def _normalize_injection_config(value: Any) -> InjectionDetectConfig:
    """规范化注入攻击检测开关配置。"""
    data = _coerce_dict(value)
    return InjectionDetectConfig(
        check_sql_injection=_coerce_bool(data.get("check_sql_injection"), True),
        check_xss=_coerce_bool(data.get("check_xss"), True),
        check_command_injection=_coerce_bool(data.get("check_command_injection"), True),
    )


def _normalize_performance_config(value: Any) -> PerformanceConfig:
    """校验超时时间与输入长度限制配置。"""
    data = _coerce_dict(value)
    llm_timeout = data.get("llm_timeout", 10)
    max_text_length = data.get("max_text_length", 10000)

    try:
        llm_timeout = int(llm_timeout)
        max_text_length = int(max_text_length)
    except (TypeError, ValueError) as exc:
        raise ParamValidationError("performance_config 中的 llm_timeout 和 max_text_length 必须为整数") from exc

    if llm_timeout <= 0:
        raise ParamValidationError("performance_config.llm_timeout 必须大于 0")
    if max_text_length <= 0:
        raise ParamValidationError("performance_config.max_text_length 必须大于 0")

    return PerformanceConfig(llm_timeout=llm_timeout, max_text_length=max_text_length)


def _validate_llm_service(llm_service: Any) -> dict[str, Any]:
    """当需要使用 LLM 能力时，校验 LLM 客户端所需字段。"""
    data = _coerce_dict(llm_service)
    if not data:
        return {}

    required_fields = ("base_url", "api_key", "model_name")
    missing = [field for field in required_fields if not str(data.get(field, "")).strip()]
    if missing:
        raise ParamValidationError(f"llm_service 缺少必要字段: {', '.join(missing)}")
    return data


def build_guardrail_config(inputs: Dict[str, Any]) -> GuardrailConfig:
    """从算子输入构建经过强校验的内部配置对象。"""
    raw_input_text = inputs.get("input_text", "")
    input_text = str(raw_input_text)
    if not input_text.strip():
        raise ParamValidationError("input_text 不能为空")

    guardrail_rules = _normalize_rules(inputs.get("guardrail_rules"))
    if not guardrail_rules:
        raise ParamValidationError("guardrail_rules 不能为空")

    private_info_config = _normalize_private_info_config(inputs.get("private_info_config"))
    llm_service = _coerce_dict(inputs.get("llm_service"))
    if (
        "private_info" in guardrail_rules
        and private_info_config.detection_mode == "llm_only"
        and not llm_service
    ):
        raise ParamValidationError("private_info_config.detection_mode=llm_only 时必须提供 llm_service")
    llm_required = (
        "private_info" in guardrail_rules
        and private_info_config.detection_mode in {"hybrid", "llm_only"}
        and bool(llm_service)
    )

    return GuardrailConfig(
        input_text=input_text,
        guardrail_rules=guardrail_rules,
        action_config=_normalize_action_config(inputs.get("action_config")),
        private_info_config=private_info_config,
        sensitive_words_config=_normalize_sensitive_words_config(inputs.get("sensitive_words_config")),
        injection_detect_config=_normalize_injection_config(inputs.get("injection_detect_config")),
        performance_config=_normalize_performance_config(inputs.get("performance_config")),
        llm_service=_validate_llm_service(llm_service) if llm_required else llm_service,
    )


def _extract_json_object(text: str) -> dict[str, Any]:
    """从 LLM 返回的纯文本或 Markdown fenced 块中提取 JSON 对象。"""
    cleaned = text.strip()
    fence_match = re.search(r"```(?:json)?\s*(\{.*\})\s*```", cleaned, re.DOTALL)
    if fence_match:
        cleaned = fence_match.group(1).strip()

    try:
        parsed = json.loads(cleaned)
        if isinstance(parsed, dict):
            return parsed
    except json.JSONDecodeError:
        pass

    start = cleaned.find("{")
    end = cleaned.rfind("}")
    if start >= 0 and end > start:
        parsed = json.loads(cleaned[start : end + 1])
        if isinstance(parsed, dict):
            return parsed

    raise ValueError("LLM 返回内容不是有效 JSON 对象")


def call_llm_api(llm_cfg: dict[str, Any], prompt: str, timeout: int) -> str:
    """调用 OpenAI 兼容的 ChatCompletion 接口，并返回模型输出文本。"""
    headers = {
        "Content-Type": "application/json",
        "Authorization": f"Bearer {llm_cfg.get('api_key')}",
    }
    payload = {
        "model": llm_cfg.get("model_name"),
        "messages": [{"role": "user", "content": prompt}],
        "temperature": 0.0,
    }

    try:
        response = requests.post(
            url=llm_cfg.get("base_url"),
            headers=headers,
            json=payload,
            timeout=timeout,
        )
        response.raise_for_status()
        resp_data = response.json()
    except requests.exceptions.Timeout as exc:
        raise LLMServiceError("LLM 服务调用超时", degraded_reason="llm_timeout") from exc
    except requests.exceptions.RequestException as exc:
        raise LLMServiceError("LLM 服务调用失败", detail=str(exc), degraded_reason="llm_service_error") from exc
    except Exception as exc:
        raise LLMServiceError("LLM 服务调用异常", detail=str(exc), degraded_reason="llm_service_error") from exc

    try:
        return resp_data["choices"][0]["message"]["content"].strip()
    except Exception as exc:
        raise LLMServiceError("LLM 响应格式异常", detail=str(exc), degraded_reason="llm_service_error") from exc


def detect_private_info_by_llm(text: str, llm_cfg: dict[str, Any], timeout: int):
    """调用配置的 LLM，以严格 JSON 格式输出语义层面的隐私风险命中项。"""
    prompt = f"""
你是文本安全检测器。请识别文本中的隐私信息，只返回 JSON，不要输出额外说明。

输出格式：
{{
  "violations": [
    {{
      "sub_type": "name_address|personal_profile|other",
      "severity": "low|medium|high",
      "reason": "命中原因",
      "matched_text": "命中片段，可为空字符串",
      "span": {{"start": 0, "end": 0}}
    }}
  ]
}}

要求：
1. 仅返回确认存在隐私风险的项。
2. span 必须基于输入原文字符位置；如果无法精确定位，可返回 start=end=0。
3. severity 只允许 low、medium、high。

待检测文本：
{text}
""".strip()

    raw = call_llm_api(llm_cfg, prompt, timeout)
    try:
        payload = _extract_json_object(raw)
    except (ValueError, json.JSONDecodeError) as exc:
        raise LLMServiceError("LLM 响应解析失败", detail=str(exc), degraded_reason="llm_service_error") from exc
    violations = payload.get("violations")
    if not isinstance(violations, list):
        raise LLMServiceError("LLM 响应缺少 violations 列表", degraded_reason="llm_service_error")
    return violations


def _hash_text(text: str) -> str:
    """生成短 SHA-256 摘要，用于日志关联且避免泄露原文。"""
    return hashlib.sha256(text.encode("utf-8")).hexdigest()[:16]


def _build_decision_payload(decision: Decision) -> dict[str, Any]:
    """将内部 Decision 数据结构序列化为对外响应格式。"""
    return {
        "hit_rules": decision.hit_rules,
        "max_severity": decision.max_severity,
        "effective_action": decision.effective_action,
        "llm_used": decision.llm_used,
        "degraded": decision.degraded,
        "degraded_reason": decision.degraded_reason,
        "text_truncated": decision.text_truncated,
    }


def process_guardrails(inputs: Dict[str, Any]) -> dict[str, Any]:
    """执行端到端护栏流程：校验、检测、聚合、决策并序列化输出。"""
    config = build_guardrail_config(inputs)
    working_text = config.input_text
    text_truncated = False

    if len(working_text) > config.performance_config.max_text_length:
        # 先截断再做后续 span 计算，保证 decision/span 数据内部一致。
        working_text = working_text[: config.performance_config.max_text_length]
        text_truncated = True

    text_hash = _hash_text(working_text)
    logger.info(
        "safety_guardrails start text_len=%s text_hash=%s rules=%s",
        len(working_text),
        text_hash,
        ",".join(config.guardrail_rules),
    )

    all_violations = []
    llm_used = False
    degraded_reason: str | None = None

    if "private_info" in config.guardrail_rules:
        private_result = detect_private_info_violations(
            text=working_text,
            private_config=config.private_info_config,
            llm_service=config.llm_service,
            llm_timeout=config.performance_config.llm_timeout,
            llm_detector=detect_private_info_by_llm,
        )
        all_violations.extend(private_result.violations)
        llm_used = llm_used or private_result.llm_used
        degraded_reason = degraded_reason or private_result.degraded_reason

    if "sensitive_words" in config.guardrail_rules:
        all_violations.extend(
            detect_sensitive_word_violations(
                text=working_text,
                config=config.sensitive_words_config,
            )
        )

    if "injection_detect" in config.guardrail_rules:
        all_violations.extend(
            detect_injection_violations(
                text=working_text,
                config=config.injection_detect_config,
            )
        )

    result = decide_action_and_result(
        text=working_text,
        violations=all_violations,
        action_config=config.action_config,
        private_config=config.private_info_config,
        llm_used=llm_used,
        degraded_reason=degraded_reason,
        text_truncated=text_truncated,
    )

    decision = Decision(
        hit_rules=result["decision"]["hit_rules"],
        max_severity=result["decision"]["max_severity"],
        effective_action=result["decision"]["effective_action"],
        llm_used=result["decision"]["llm_used"],
        degraded=result["decision"]["degraded"],
        degraded_reason=result["decision"]["degraded_reason"],
        text_truncated=result["decision"]["text_truncated"],
    )

    logger.info(
        "safety_guardrails end text_hash=%s violations=%s action=%s degraded=%s",
        text_hash,
        len(all_violations),
        result["action"],
        decision.degraded,
    )
    result["decision"] = _build_decision_payload(decision)
    return result
