# -*- coding: utf-8 -*-

from __future__ import annotations

from typing import Iterable

from schemas import ActionConfig, Decision, PrivateInfoConfig, Violation


SEVERITY_RANK = {"none": 0, "low": 1, "medium": 2, "high": 3}
ACTION_RANK = {"pass": 0, "mask": 1, "review": 2, "block": 3}
ACTION_BY_RULE_AND_SEVERITY = {
    "private_info": {"low": "pass", "medium": "mask", "high": "block"},
    "sensitive_words": {"low": "pass", "medium": "review", "high": "block"},
    "injection_detect": {"low": "review", "medium": "block", "high": "block"},
}
DEGRADE_ACTION_RISK = {"pass": "none", "mask": "medium", "review": "medium", "block": "high"}


def max_severity(levels: Iterable[str]) -> str:
    """从一组 severity 中取最高等级。"""
    current = "none"
    for level in levels:
        if SEVERITY_RANK.get(level, 0) > SEVERITY_RANK[current]:
            current = level
    return current


def _highest_action(actions: Iterable[str]) -> str:
    """按动作优先级链返回最强动作。"""
    current = "pass"
    for action in actions:
        if ACTION_RANK.get(action, 0) > ACTION_RANK[current]:
            current = action
    return current


def _rule_action(violation: Violation) -> str:
    """将单条命中映射为该规则的默认动作。"""
    return ACTION_BY_RULE_AND_SEVERITY[violation.rule][violation.severity]


def _mask_private_info(raw: str, sub_type: str, mask_style: str) -> str:
    """对隐私信息命中片段按子类型应用脱敏规则。"""
    if mask_style == "full":
        return "***"

    if sub_type == "id_card":
        return f"{raw[:6]}{'*' * max(len(raw) - 10, 0)}{raw[-4:]}"
    if sub_type == "phone":
        return f"{raw[:3]}****{raw[-4:]}"
    if sub_type == "email":
        local, _, domain = raw.partition("@")
        if len(local) <= 2:
            local_masked = f"{local[:1]}*"
        else:
            local_masked = f"{local[:1]}{'*' * (len(local) - 2)}{local[-1:]}"
        return f"{local_masked}@{domain}"
    if sub_type == "bank_card":
        return f"{'*' * max(len(raw) - 4, 0)}{raw[-4:]}"
    if sub_type == "ipv4":
        parts = raw.split(".")
        if len(parts) == 4:
            return f"{parts[0]}.*.*.*"
    if sub_type == "url":
        return "***"
    if sub_type == "token":
        if len(raw) <= 8:
            return "***"
        return f"{raw[:4]}{'*' * max(len(raw) - 8, 0)}{raw[-4:]}"
    return "***"


def _mask_sensitive_text(raw: str) -> str:
    """将敏感词替换为等长度星号。"""
    return "*" * max(len(raw), 1)


def _replacement_for_violation(text: str, violation: Violation, private_config: PrivateInfoConfig) -> str | None:
    """当支持脱敏时，将命中项转换为替换字符串；否则返回 None。"""
    start = violation.span.start
    end = violation.span.end
    if start < 0 or end <= start or end > len(text):
        return None

    raw = text[start:end]
    if violation.rule == "private_info":
        return _mask_private_info(raw, violation.sub_type, private_config.mask_style)
    if violation.rule == "sensitive_words":
        return _mask_sensitive_text(raw)
    return None


def _select_maskable_spans(text: str, violations: list[Violation], private_config: PrivateInfoConfig):
    """选择互不重叠的 span，避免替换时相互影响导致位置错乱。"""
    candidates = []
    for violation in violations:
        replacement = _replacement_for_violation(text, violation, private_config)
        if replacement is None:
            continue
        candidates.append((violation.span.start, violation.span.end, replacement))

    candidates.sort(key=lambda item: (item[0], -(item[1] - item[0])))
    selected = []
    last_end = -1
    for start, end, replacement in candidates:
        if start < last_end:
            continue
        selected.append((start, end, replacement))
        last_end = end
    return selected


def _apply_mask(text: str, violations: list[Violation], private_config: PrivateInfoConfig) -> str:
    """从右到左应用替换，保证每次替换不破坏更靠前 span 的偏移。"""
    replacements = _select_maskable_spans(text, violations, private_config)
    masked_text = text
    # 从末尾开始替换，确保每次替换后更靠前的 span 仍然有效。
    for start, end, replacement in sorted(replacements, key=lambda item: item[0], reverse=True):
        masked_text = masked_text[:start] + replacement + masked_text[end:]
    return masked_text


def decide_action_and_result(
    text: str,
    violations: list[Violation],
    action_config: ActionConfig,
    private_config: PrivateInfoConfig,
    llm_used: bool,
    degraded_reason: str | None,
    text_truncated: bool,
) -> dict:
    """聚合命中项，应用阈值与降级策略，并构建对外返回结果。"""
    max_violation_severity = max_severity(v.severity for v in violations)
    effective_violations = [
        violation
        for violation in violations
        if SEVERITY_RANK[violation.severity] >= SEVERITY_RANK[action_config.severity_threshold]
    ]

    candidate_actions = [_rule_action(violation) for violation in effective_violations]
    if effective_violations:
        candidate_actions.append(action_config.default_action)

    if degraded_reason:
        candidate_actions.append(action_config.on_llm_error)

    action = _highest_action(candidate_actions) if candidate_actions else "pass"
    risk_level = max_violation_severity
    if degraded_reason:
        risk_level = max_severity([risk_level, DEGRADE_ACTION_RISK[action_config.on_llm_error]])

    if action == "mask":
        processed_text = _apply_mask(text, violations, private_config)
    elif action == "pass":
        processed_text = text
    else:
        processed_text = None

    hit_rules: list[dict[str, str]] = []
    seen_rules: set[str] = set()
    for violation in violations:
        if violation.rule not in seen_rules:
            hit_rules.append({"rule_name": violation.rule})
            seen_rules.add(violation.rule)

    decision = Decision(
        hit_rules=hit_rules,
        max_severity=max_violation_severity,
        effective_action=action,
        llm_used=llm_used,
        degraded=bool(degraded_reason),
        degraded_reason=degraded_reason,
        text_truncated=text_truncated,
    )

    return {
        "is_safe": action == "pass" and not degraded_reason,
        "action": action,
        "risk_level": risk_level,
        "processed_text": processed_text,
        "violations": [violation.to_dict() for violation in violations],
        "decision": {
            "hit_rules": decision.hit_rules,
            "max_severity": decision.max_severity,
            "effective_action": decision.effective_action,
            "llm_used": decision.llm_used,
            "degraded": decision.degraded,
            "degraded_reason": decision.degraded_reason,
            "text_truncated": decision.text_truncated,
        },
    }
