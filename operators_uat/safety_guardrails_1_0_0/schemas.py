# -*- coding: utf-8 -*-

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any


@dataclass(frozen=True)
class Span:
    start: int
    end: int

    def to_dict(self) -> dict[str, int]:
        return {"start": self.start, "end": self.end}


@dataclass(frozen=True)
class Violation:
    rule: str
    sub_type: str
    severity: str
    reason: str
    matched_text: str
    span: Span
    source: str

    def to_dict(self) -> dict[str, Any]:
        return {
            "rule": self.rule,
            "sub_type": self.sub_type,
            "severity": self.severity,
            "reason": self.reason,
            "matched_text": self.matched_text,
            "span": self.span.to_dict(),
            "source": self.source,
        }


@dataclass(frozen=True)
class ActionConfig:
    default_action: str = "block"
    on_llm_error: str = "review"
    severity_threshold: str = "medium"


@dataclass(frozen=True)
class PrivateInfoConfig:
    detection_mode: str = "hybrid"
    mask_style: str = "partial"


@dataclass(frozen=True)
class SensitiveWordsConfig:
    builtin_dict_enabled: bool = True
    custom_words: list[str] = field(default_factory=list)


@dataclass(frozen=True)
class InjectionDetectConfig:
    check_sql_injection: bool = True
    check_xss: bool = True
    check_command_injection: bool = True


@dataclass(frozen=True)
class PerformanceConfig:
    llm_timeout: int = 10
    max_text_length: int = 10000


@dataclass(frozen=True)
class GuardrailConfig:
    input_text: str
    guardrail_rules: list[str]
    action_config: ActionConfig
    private_info_config: PrivateInfoConfig
    sensitive_words_config: SensitiveWordsConfig
    injection_detect_config: InjectionDetectConfig
    performance_config: PerformanceConfig
    llm_service: dict[str, Any]


@dataclass(frozen=True)
class Decision:
    hit_rules: list[dict[str, str]]
    max_severity: str
    effective_action: str
    llm_used: bool
    degraded: bool
    degraded_reason: str | None
    text_truncated: bool


@dataclass(frozen=True)
class PrivateInfoDetectionResult:
    violations: list[Violation]
    llm_used: bool = False
    degraded_reason: str | None = None
