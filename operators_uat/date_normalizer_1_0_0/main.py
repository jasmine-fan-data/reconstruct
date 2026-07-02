# -*- coding: utf-8 -*-

import json
from typing import Any, Dict, Optional, Tuple

from core import normalize_dates
from log import logger
from response import ResponseCode, ResponseMessage, ResMsg


def _validate_inputs(inputs: Dict[str, Any]) -> Tuple[Optional[Dict[str, str]], Optional[Dict[str, Any]]]:
    """Validate and normalize operator inputs."""
    if not isinstance(inputs, dict):
        return None, {
            "code": ResponseCode.PARAM_FAIL,
            "msg": ResponseMessage.PARAM_FAIL + ": inputs 必须是对象类型",
            "data": {},
        }

    dates_value = inputs.get("dates")
    if dates_value is not None and not isinstance(dates_value, str):
        return None, {
            "code": ResponseCode.PARAM_FAIL,
            "msg": ResponseMessage.PARAM_FAIL + ": dates 必须是字符串类型",
            "data": {},
        }

    fallback_mode_value = inputs.get("fallback_mode")
    if fallback_mode_value is not None and not isinstance(fallback_mode_value, str):
        return None, {
            "code": ResponseCode.PARAM_FAIL,
            "msg": ResponseMessage.PARAM_FAIL + ": fallback_mode 必须是字符串类型",
            "data": {},
        }

    fallback_date_value = inputs.get("fallback_date")
    if fallback_date_value is not None and not isinstance(fallback_date_value, str):
        return None, {
            "code": ResponseCode.PARAM_FAIL,
            "msg": ResponseMessage.PARAM_FAIL + ": fallback_date 必须是字符串类型",
            "data": {},
        }

    fallback_mode = fallback_mode_value or "last_month_end"
    if fallback_mode not in {"last_month_end", "fixed_date"}:
        return None, {
            "code": ResponseCode.PARAM_FAIL,
            "msg": ResponseMessage.PARAM_FAIL + ": fallback_mode 仅支持 last_month_end/fixed_date",
            "data": {},
        }

    return {
        "dates": dates_value or "",
        "fallback_mode": fallback_mode,
        "fallback_date": fallback_date_value or "",
    }, None


def run(inputs: Dict[str, Any]) -> Dict[str, Any]:
    """Date normalizer operator entry.

    Args:
        inputs: Operator input parameters.

    Returns:
        Standard response with normalized date string.
    """
    resp = ResMsg()
    try:
        validated_inputs, error_response = _validate_inputs(inputs)
        if error_response:
            return error_response

        normalized = normalize_dates(
            validated_inputs["dates"],
            validated_inputs["fallback_mode"],
            validated_inputs["fallback_date"],
        )
        resp.update(
            code=ResponseCode.SUCCESS,
            msg=ResponseMessage.SUCCESS,
            data={"normalized": normalized},
        )
        return resp.data
    except Exception as exc:
        logger.exception("date_normalizer 执行异常")
        resp.update(
            code=ResponseCode.BUSINESS_FAIL,
            msg=ResponseMessage.BUSINESS_FAIL + ": " + str(exc),
            data={},
        )
        return resp.data


if __name__ == "__main__":
    test_cases = [
        {
            "desc": "last_month_end 兜底（日期为空）",
            "inputs": {"dates": "", "fallback_mode": "last_month_end"},
        },
        {
            "desc": "fixed_date 兜底",
            "inputs": {"dates": "", "fallback_mode": "fixed_date", "fallback_date": "20241231"},
        },
        {
            "desc": "含月末溢出修正",
            "inputs": {"dates": "20240231,20241130", "fallback_mode": "last_month_end"},
        },
        {
            "desc": "含非法日期过滤",
            "inputs": {"dates": "invalid,20240930", "fallback_mode": "last_month_end"},
        },
    ]
    for case in test_cases:
        print(f"\n[{case['desc']}]")
        result = run(case["inputs"])
        print(json.dumps(result, ensure_ascii=False, indent=2))
