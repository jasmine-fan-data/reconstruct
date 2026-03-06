# -*- coding: utf-8 -*-

import json
from typing import Any, Dict

from core import normalize_dates
from log import logger
from response import ResponseCode, ResponseMessage, ResMsg


def run(inputs: Dict[str, Any]) -> Dict[str, Any]:
    """Date normalizer operator entry.

    Args:
        inputs: Operator input parameters.

    Returns:
        Standard response with normalized date string.
    """
    resp = ResMsg()
    try:
        dates = str(inputs.get("dates") or "")
        fallback_mode = str(inputs.get("fallback_mode") or "last_month_end")
        fallback_date = str(inputs.get("fallback_date") or "")

        if fallback_mode not in {"last_month_end", "fixed_date"}:
            resp.update(
                code=ResponseCode.PARAM_FAIL,
                msg=ResponseMessage.PARAM_FAIL + ": fallback_mode 仅支持 last_month_end/fixed_date",
                data={},
            )
            return resp.data

        normalized = normalize_dates(dates, fallback_mode, fallback_date)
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
