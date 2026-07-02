# -*- coding: utf-8 -*-

import json
from typing import Any, Dict

from core import METER_FACTORS, format_unit
from log import logger
from response import ResponseCode, ResponseMessage, ResMsg


def run(inputs: Dict[str, Any]) -> Dict[str, Any]:
    """Unit normalizer operator entry.

    Args:
        inputs: Operator input parameters.

    Returns:
        Standard response with formatted value string.
    """
    resp = ResMsg()
    try:
        index_value = str(inputs.get("index_value") or "")
        meter = str(inputs.get("meter") or "无")
        meter_type = str(inputs.get("meter_type") or "无")

        if not index_value:
            resp.update(code=ResponseCode.PARAM_FAIL, msg=ResponseMessage.PARAM_FAIL + ": index_value 不能为空", data={})
            return resp.data
        if meter != "无" and meter not in METER_FACTORS:
            resp.update(code=ResponseCode.PARAM_FAIL, msg=ResponseMessage.PARAM_FAIL + ": meter 非法", data={})
            return resp.data
        if meter_type not in {"元", "户数", "百分比", "无"}:
            resp.update(code=ResponseCode.PARAM_FAIL, msg=ResponseMessage.PARAM_FAIL + ": meter_type 非法", data={})
            return resp.data

        normalized = format_unit(index_value=index_value, meter=meter, meter_type=meter_type)
        resp.update(code=ResponseCode.SUCCESS, msg=ResponseMessage.SUCCESS, data={"normalized": normalized})
        return resp.data

    except Exception as exc:
        logger.exception("unit_normalizer 执行异常")
        resp.update(code=ResponseCode.BUSINESS_FAIL, msg=ResponseMessage.BUSINESS_FAIL + ": " + str(exc), data={"normalized": ""})
        return resp.data


if __name__ == "__main__":
    test_cases = [
        {
            "desc": "元类型自动缩放",
            "inputs": {"index_value": "123456789", "meter": "无", "meter_type": "元"},
        },
        {
            "desc": "元类型固定万元",
            "inputs": {"index_value": "12345678.9", "meter": "万元", "meter_type": "元"},
        },
        {
            "desc": "百分比类型",
            "inputs": {"index_value": "0.853", "meter": "无", "meter_type": "百分比"},
        },
        {
            "desc": "户数类型",
            "inputs": {"index_value": "1200", "meter": "无", "meter_type": "户数"},
        },
        {
            "desc": "index_value 为空",
            "inputs": {"index_value": "", "meter": "无", "meter_type": "元"},
        },
    ]
    for case in test_cases:
        print(f"\n[{case['desc']}]")
        result = run(case["inputs"])
        print(json.dumps(result, ensure_ascii=False, indent=2))
