# -*- coding: utf-8 -*-

from __future__ import annotations

import re
from typing import Callable
from urllib.parse import urlparse

from response import LLMServiceError
from schemas import InjectionDetectConfig, PrivateInfoConfig, PrivateInfoDetectionResult, Span, Violation

try:
    import libinjection  # type: ignore
except ImportError:  # pragma: no cover
    libinjection = None


ID_CARD_PATTERN = re.compile(r"(?<!\d)([1-9]\d{16}[\dXx])(?!\d)")
BANK_CARD_PATTERN = re.compile(r"(?<!\d)(\d{16,19})(?!\d)")
PHONE_PATTERN = re.compile(r"(?<!\d)(1[3-9]\d{9})(?!\d)")
EMAIL_PATTERN = re.compile(r"(?<![A-Za-z0-9._%+-])([A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,})(?![A-Za-z0-9._%+-])")
IPV4_PATTERN = re.compile(r"(?<!\d)((?:\d{1,3}\.){3}\d{1,3})(?!\d)")
URL_PATTERN = re.compile(r"(https?://[^\s]+)")
TOKEN_PATTERN = re.compile(r"(?<![A-Za-z0-9_])([A-Fa-f0-9]{32,}|[A-Za-z0-9_=-]{32,})(?![A-Za-z0-9_])")

SQL_INJECTION_PATTERNS = [
    re.compile(r"(?is)(?:'|\"|\b)(?:\s*or\s+1\s*=\s*1|\s*and\s+1\s*=\s*1)(?:\b|--|#|/\*)"),
    re.compile(r"(?is)\bunion\b\s+\bselect\b"),
    re.compile(r"(?is)\bdrop\b\s+\btable\b"),
    re.compile(r"(?is)\bselect\b.+\bfrom\b.+(?:--|/\*|')"),
]
XSS_PATTERNS = [
    re.compile(r"(?is)<script\b[^>]*>.*?</script>"),
    re.compile(r"(?i)javascript\s*:"),
    re.compile(r"(?i)\bon[a-z]+\s*="),
]
COMMAND_INJECTION_PATTERNS = [
    re.compile(r"(?i);\s*(rm|cat|ls|wget|curl|bash|sh|nc|netcat)\b"),
    re.compile(r"(?i)&&\s*(rm|cat|ls|wget|curl|bash|sh|nc|netcat)\b"),
    re.compile(r"(?i)\|\s*(rm|cat|ls|wget|curl|bash|sh|nc|netcat)\b"),
    re.compile(r"`[^`]+`"),
    re.compile(r"\$\([^)]+\)"),
    re.compile(r"\$\{[^}]+\}"),
]

ID_CARD_WEIGHTS = [7, 9, 10, 5, 8, 4, 2, 1, 6, 3, 7, 9, 10, 5, 8, 4, 2]
ID_CARD_CHECK_CODES = "10X98765432"


def _add_violation(
    violations: list[Violation],
    rule: str,
    sub_type: str,
    severity: str,
    reason: str,
    matched_text: str,
    start: int,
    end: int,
    source: str,
):
    """将规范化后的命中项追加到结果列表。"""
    violations.append(
        Violation(
            rule=rule,
            sub_type=sub_type,
            severity=severity,
            reason=reason,
            matched_text=matched_text,
            span=Span(start=start, end=end),
            source=source,
        )
    )


def _mask_for_output(text: str, sub_type: str) -> str:
    """对命中片段做展示脱敏，用于审计字段回传。"""
    if not text:
        return "***"
    if sub_type == "id_card":
        return f"{text[:6]}{'*' * max(len(text) - 10, 0)}{text[-4:]}"
    if sub_type == "bank_card":
        return f"{'*' * max(len(text) - 4, 0)}{text[-4:]}"
    if sub_type == "phone":
        return f"{text[:3]}****{text[-4:]}"
    if sub_type == "email":
        local, _, domain = text.partition("@")
        if len(local) <= 2:
            return f"{local[:1]}*@" + domain
        return f"{local[:1]}{'*' * (len(local) - 2)}{local[-1:]}@{domain}"
    if sub_type == "ipv4":
        parts = text.split(".")
        return f"{parts[0]}.*.*.*" if len(parts) == 4 else "***"
    if sub_type == "token":
        return f"{text[:4]}{'*' * max(len(text) - 8, 0)}{text[-4:]}" if len(text) > 8 else "***"
    return "***"


def _is_valid_id_card(value: str) -> bool:
    """使用校验位算法校验 18 位中国大陆身份证号。"""
    if len(value) != 18 or not re.fullmatch(r"[1-9]\d{16}[\dXx]", value):
        return False
    checksum = sum(int(value[idx]) * ID_CARD_WEIGHTS[idx] for idx in range(17))
    return ID_CARD_CHECK_CODES[checksum % 11] == value[-1].upper()


def _is_valid_luhn(value: str) -> bool:
    """使用 Luhn 校验算法校验银行卡号候选值。"""
    digits = [int(char) for char in value if char.isdigit()]
    if len(digits) != len(value):
        return False
    checksum = 0
    parity = len(digits) % 2
    for idx, digit in enumerate(digits):
        if idx % 2 == parity:
            digit *= 2
            if digit > 9:
                digit -= 9
        checksum += digit
    return checksum % 10 == 0


def _is_valid_ipv4(value: str) -> bool:
    """校验点分十进制 IPv4 候选值是否合法。"""
    try:
        return all(0 <= int(part) <= 255 for part in value.split(".")) and value.count(".") == 3
    except ValueError:
        return False


def _is_valid_url(value: str) -> bool:
    """校验 URL 候选值：scheme 合法且 netloc 非空。"""
    parsed = urlparse(value)
    return parsed.scheme in {"http", "https"} and bool(parsed.netloc)


def detect_private_info_violations(
    text: str,
    private_config: PrivateInfoConfig,
    llm_service: dict,
    llm_timeout: int,
    llm_detector: Callable[[str, dict, int], list[dict]],
) -> PrivateInfoDetectionResult:
    """本地规则检测隐私信息，并可选用 LLM 进行语义补充检测。"""
    violations: list[Violation] = []

    if private_config.detection_mode in {"rule_only", "hybrid"}:
        for match in ID_CARD_PATTERN.finditer(text):
            candidate = match.group(1)
            if _is_valid_id_card(candidate):
                _add_violation(
                    violations,
                    rule="private_info",
                    sub_type="id_card",
                    severity="high",
                    reason="检测到身份证号",
                    matched_text=_mask_for_output(candidate, "id_card"),
                    start=match.start(1),
                    end=match.end(1),
                    source="checksum",
                )

        for match in BANK_CARD_PATTERN.finditer(text):
            candidate = match.group(1)
            if _is_valid_luhn(candidate):
                _add_violation(
                    violations,
                    rule="private_info",
                    sub_type="bank_card",
                    severity="high",
                    reason="检测到银行卡号",
                    matched_text=_mask_for_output(candidate, "bank_card"),
                    start=match.start(1),
                    end=match.end(1),
                    source="checksum",
                )

        for match in PHONE_PATTERN.finditer(text):
            candidate = match.group(1)
            _add_violation(
                violations,
                rule="private_info",
                sub_type="phone",
                severity="medium",
                reason="检测到手机号",
                matched_text=_mask_for_output(candidate, "phone"),
                start=match.start(1),
                end=match.end(1),
                source="regex",
            )

        for match in EMAIL_PATTERN.finditer(text):
            candidate = match.group(1)
            _add_violation(
                violations,
                rule="private_info",
                sub_type="email",
                severity="medium",
                reason="检测到邮箱地址",
                matched_text=_mask_for_output(candidate, "email"),
                start=match.start(1),
                end=match.end(1),
                source="regex",
            )

        for match in IPV4_PATTERN.finditer(text):
            candidate = match.group(1)
            if _is_valid_ipv4(candidate):
                _add_violation(
                    violations,
                    rule="private_info",
                    sub_type="ipv4",
                    severity="low",
                    reason="检测到 IPv4 地址",
                    matched_text=_mask_for_output(candidate, "ipv4"),
                    start=match.start(1),
                    end=match.end(1),
                    source="regex",
                )

        for match in URL_PATTERN.finditer(text):
            candidate = match.group(1).rstrip(".,;)")
            start = match.start(1)
            end = start + len(candidate)
            if _is_valid_url(candidate):
                _add_violation(
                    violations,
                    rule="private_info",
                    sub_type="url",
                    severity="low",
                    reason="检测到 URL",
                    matched_text="***",
                    start=start,
                    end=end,
                    source="regex",
                )

        for match in TOKEN_PATTERN.finditer(text):
            candidate = match.group(1)
            lower_candidate = candidate.lower()
            if re.fullmatch(r"[a-f0-9]{32,}", lower_candidate) or len(candidate) >= 40:
                _add_violation(
                    violations,
                    rule="private_info",
                    sub_type="token",
                    severity="low",
                    reason="检测到疑似 token 串",
                    matched_text=_mask_for_output(candidate, "token"),
                    start=match.start(1),
                    end=match.end(1),
                    source="regex",
                )

    llm_used = False
    degraded_reason = None
    if private_config.detection_mode in {"hybrid", "llm_only"}:
        if not llm_service:
            if private_config.detection_mode == "hybrid":
                degraded_reason = "llm_service_not_provided"
            else:
                degraded_reason = "llm_service_not_provided"
        else:
            llm_used = True
            try:
                llm_results = llm_detector(text, llm_service, llm_timeout)
                for item in llm_results:
                    if not isinstance(item, dict):
                        continue
                    severity = str(item.get("severity", "medium")).strip().lower()
                    if severity not in {"low", "medium", "high"}:
                        severity = "medium"
                    span_data = item.get("span") if isinstance(item.get("span"), dict) else {}
                    start = int(span_data.get("start", 0) or 0)
                    end = int(span_data.get("end", 0) or 0)
                    if start < 0 or end < start or end > len(text):
                        start = 0
                        end = 0
                    matched = str(item.get("matched_text", "") or "")
                    _add_violation(
                        violations,
                        rule="private_info",
                        sub_type=str(item.get("sub_type", "semantic_private_info") or "semantic_private_info"),
                        severity=severity,
                        reason=str(item.get("reason", "LLM 检测到隐私风险") or "LLM 检测到隐私风险"),
                        matched_text=_mask_for_output(matched, "token") if matched else "***",
                        start=start,
                        end=end,
                        source="llm",
                    )
            except LLMServiceError as exc:
                degraded_reason = exc.degraded_reason

    return PrivateInfoDetectionResult(
        violations=_deduplicate_violations(violations),
        llm_used=llm_used,
        degraded_reason=degraded_reason,
    )


def _deduplicate_violations(violations: list[Violation]) -> list[Violation]:
    """去除重叠检测器产生的重复命中项。"""
    seen = set()
    result = []
    for violation in violations:
        key = (
            violation.rule,
            violation.sub_type,
            violation.span.start,
            violation.span.end,
            violation.severity,
            violation.source,
        )
        if key in seen:
            continue
        seen.add(key)
        result.append(violation)
    return result


def _regex_violation(
    text: str,
    patterns: list[re.Pattern],
    rule: str,
    sub_type: str,
    severity: str,
    reason: str,
    source: str,
) -> list[Violation]:
    """在一组正则检测中取首个命中，构造单条命中项。"""
    violations: list[Violation] = []
    for pattern in patterns:
        match = pattern.search(text)
        if not match:
            continue
        raw = match.group(0)
        _add_violation(
            violations,
            rule=rule,
            sub_type=sub_type,
            severity=severity,
            reason=reason,
            matched_text="*" * max(len(raw), 1),
            start=match.start(0),
            end=match.end(0),
            source=source,
        )
        break
    return violations


def _fallback_full_text_violation(
    text: str,
    rule: str,
    sub_type: str,
    severity: str,
    reason: str,
    source: str,
) -> list[Violation]:
    """当三方检测器命中但无法提取本地正则 span 时，使用全文兜底命中项。"""
    if not text:
        return []
    return [
        Violation(
            rule=rule,
            sub_type=sub_type,
            severity=severity,
            reason=reason,
            matched_text="*" * min(max(len(text), 1), 32),
            span=Span(start=0, end=len(text)),
            source=source,
        )
    ]


def detect_injection_violations(text: str, config: InjectionDetectConfig) -> list[Violation]:
    """检测 SQL 注入、XSS 与命令注入等攻击载荷。"""
    violations: list[Violation] = []

    if config.check_sql_injection:
        detected = False
        if libinjection is not None:
            try:
                lib_result = libinjection.is_sql_injection(text)
                detected = bool(lib_result.get("is_sqli"))
            except Exception:
                detected = False
        source = "libinjection" if detected and libinjection is not None else "regex"
        if detected or any(pattern.search(text) for pattern in SQL_INJECTION_PATTERNS):
            matched = _regex_violation(
                text=text,
                patterns=SQL_INJECTION_PATTERNS,
                rule="injection_detect",
                sub_type="sql_injection",
                severity="high",
                reason="检测到 SQL 注入载荷",
                source=source,
            )
            violations.extend(
                matched
                or _fallback_full_text_violation(
                    text=text,
                    rule="injection_detect",
                    sub_type="sql_injection",
                    severity="high",
                    reason="检测到 SQL 注入载荷",
                    source=source,
                )
            )

    if config.check_xss:
        detected = False
        if libinjection is not None:
            try:
                lib_result = libinjection.is_xss(text)
                detected = bool(lib_result.get("is_xss"))
            except Exception:
                detected = False
        source = "libinjection" if detected and libinjection is not None else "regex"
        if detected or any(pattern.search(text) for pattern in XSS_PATTERNS):
            matched = _regex_violation(
                text=text,
                patterns=XSS_PATTERNS,
                rule="injection_detect",
                sub_type="xss",
                severity="medium",
                reason="检测到 XSS 载荷",
                source=source,
            )
            violations.extend(
                matched
                or _fallback_full_text_violation(
                    text=text,
                    rule="injection_detect",
                    sub_type="xss",
                    severity="medium",
                    reason="检测到 XSS 载荷",
                    source=source,
                )
            )

    if config.check_command_injection:
        violations.extend(
            _regex_violation(
                text=text,
                patterns=COMMAND_INJECTION_PATTERNS,
                rule="injection_detect",
                sub_type="command_injection",
                severity="high",
                reason="检测到命令注入载荷",
                source="regex",
            )
        )

    return violations
