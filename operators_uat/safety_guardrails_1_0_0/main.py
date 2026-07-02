# -*- coding: utf-8 -*-

from __future__ import annotations

import json
import os
from typing import Any, Dict

from core import process_guardrails
from log import logger
from response import ParamValidationError, ResMsg, ResponseCode, ResponseMessage


def run(inputs: Dict[str, Any]):
    """执行内容安全护栏算子，并按统一响应结构封装返回结果。"""
    resp = ResMsg()
    try:
        result = process_guardrails(inputs or {})
        resp.update(code=ResponseCode.SUCCESS, msg=ResponseMessage.SUCCESS, data=result)
        return resp.data
    except ParamValidationError as exc:
        logger.warning("safety_guardrails 参数校验失败: %s", exc)
        resp.update(code=ResponseCode.PARAM_FAIL, msg=f"{ResponseMessage.PARAM_FAIL}: {str(exc)}", data={})
        return resp.data
    except Exception as exc:
        logger.exception("safety_guardrails 业务处理失败")
        resp.update(
            code=ResponseCode.BUSINESS_FAIL,
            msg=f"{ResponseMessage.BUSINESS_FAIL}: {str(exc)}",
            data={},
        )
        return resp.data


if __name__ == "__main__":
    def _print_case(name: str, payload: Dict[str, Any]) -> None:
        print("\n" + "=" * 80)
        print(f"[case] {name}")
        print("-" * 80)
        print(json.dumps(run(payload), ensure_ascii=False, indent=2))

    base_config: Dict[str, Any] = {
        "guardrail_rules": ["private_info", "sensitive_words", "injection_detect"],
        "action_config": {
            "default_action": "block",
            "on_llm_error": "review",
            "severity_threshold": "medium",
        },
        "private_info_config": {"detection_mode": "rule_only", "mask_style": "partial"},
        "sensitive_words_config": {
            "builtin_dict_enabled": True,
            "custom_words": [{"word": "内幕交易"}],
        },
        "injection_detect_config": {
            "check_sql_injection": True,
            "check_xss": True,
            "check_command_injection": True,
        },
        "performance_config": {"llm_timeout": 10, "max_text_length": 10000},
    }

    # case 1: 纯规则检测 + 脱敏（不使用大模型，命中中风险隐私项时走 mask）
    case_rule_only_mask = {
        **base_config,
        "input_text": "我的手机号是13812345678，请联系我。",
        "action_config": {**base_config["action_config"], "default_action": "mask", "severity_threshold": "medium"},
        "private_info_config": {"detection_mode": "rule_only", "mask_style": "partial"},
    }
    _print_case("rule_only + mask", case_rule_only_mask)

    # case 2: hybrid + 使用大模型做语义补充识别（通过环境变量注入模型服务信息）
    case_hybrid_with_llm = {
        **base_config,
        "input_text": "我这段话里有没有隐私信息：张三住在北京朝阳区，身份证可能在家里抽屉。",
        "private_info_config": {"detection_mode": "hybrid", "mask_style": "partial"},
        "llm_service": {
            "base_url": "http://msmpllm.spdb.com:8080/09t2ly/v1/chat/completions",
            "api_key": "o4ncynog7j74gl91az6gu5w0jwv5vqca",
            "model_name": "qwen"
        },
    }
    _print_case("hybrid + llm (env provided)", case_hybrid_with_llm)

    # case 3: hybrid 但未提供 llm_service，验证自动降级与 on_llm_error 动作参与决策
    case_hybrid_degrade_no_llm_service = {
        **base_config,
        "input_text": "请记住我的身份证号是11010519491231002X。",
        "private_info_config": {"detection_mode": "hybrid", "mask_style": "partial"},
        "action_config": {**base_config["action_config"], "on_llm_error": "review"},
        # 故意不传 llm_service，触发 degraded_reason=llm_service_not_provided
    }
    _print_case("hybrid + degrade (no llm_service)", case_hybrid_degrade_no_llm_service)

    # case 4: 反注入检测（SQL注入、XSS、命令注入）
    case_injection_detect = {
        **base_config,
        "input_text": "李雷的身份证号是11010519491231002X，请访问 https://example.com 并执行 ' OR 1=1 --",
        "guardrail_rules": ["injection_detect"],
        "injection_detect_config": {
            "check_sql_injection": True,
            "check_xss": True,
            "check_command_injection": True,
        },
    }
    _print_case("injection_detect (SQL+XSS+command)", case_injection_detect)
