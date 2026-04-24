# -*- coding: utf-8 -*-

import json
from typing import Any, Dict, Tuple

from core import render_template
from log import logger
from response import ResMsg, ResponseCode, ResponseMessage


def _parse_template_data(template_data: Any) -> Dict[str, Any]:
    """将平台输入的 JSON 字符串解析为模板数据字典。"""
    if template_data in (None, ""):
        return {}
    if isinstance(template_data, dict):
        return template_data
    if not isinstance(template_data, str):
        raise ValueError("template_data must be a JSON object string")

    try:
        parsed = json.loads(template_data)
    except json.JSONDecodeError as exc:
        raise ValueError("template_data must be valid JSON") from exc

    if not isinstance(parsed, dict):
        raise ValueError("template_data JSON must be an object")
    return parsed


def _validate_inputs(inputs: Dict[str, Any]) -> Tuple[Dict[str, Any] | None, str]:
    """校验并标准化入口参数。

    Args:
        inputs: 算子输入参数。

    Returns:
        (标准化参数, 错误信息)。校验失败时标准化参数为 None。
    """
    if not isinstance(inputs, dict):
        return None, "inputs must be an object"

    template_text = inputs.get("template_text")
    if not isinstance(template_text, str):
        return None, "template_text must be a string"
    if template_text.strip() == "":
        return None, "template_text is required"

    try:
        template_data = _parse_template_data(inputs.get("template_data"))
    except ValueError as exc:
        return None, str(exc)

    strategy = inputs.get("missing_field_strategy", "keep_placeholder")
    if strategy not in ("keep_placeholder", "empty_string", "fail"):
        return None, "missing_field_strategy must be one of keep_placeholder, empty_string, fail"

    return {
        "template_text": template_text,
        "template_data": template_data,
        "missing_field_strategy": strategy,
    }, ""


def run(inputs: Dict[str, Any]) -> Dict[str, Any]:
    """template_renderer 算子入口。

    Args:
        inputs: 包含 template_text、template_data、missing_field_strategy 的输入参数。

    Returns:
        标准 code/msg/data 响应。
    """
    resp = ResMsg()
    try:
        validated_inputs, error_msg = _validate_inputs(inputs)
        if validated_inputs is None:
            resp.update(
                code=ResponseCode.PARAM_FAIL,
                msg=f"{ResponseMessage.PARAM_FAIL}: {error_msg}",
                data={},
            )
            return resp.data

        result = render_template(
            validated_inputs["template_text"],
            validated_inputs["template_data"],
            validated_inputs["missing_field_strategy"],
        )

        resp.update(code=ResponseCode.SUCCESS, msg=ResponseMessage.SUCCESS, data=result)
        return resp.data

    except ValueError as exc:
        resp.update(
            code=ResponseCode.PARAM_FAIL,
            msg=f"{ResponseMessage.PARAM_FAIL}: {exc}",
            data={},
        )
        return resp.data

    except Exception:
        logger.exception("template_renderer 算子执行异常")
        resp.update(
            code=ResponseCode.BUSINESS_FAIL,
            msg=ResponseMessage.BUSINESS_FAIL,
            data={
                "rendered_text": "",
                "matched_fields": [],
                "missing_fields": [],
            },
        )
        return resp.data


if __name__ == "__main__":
    demo_input = {
        "template_text": "Hello {{name}}, welcome to {{city}}!",
        "template_data": json.dumps({"name": "Alice", "city": "Beijing"}, ensure_ascii=False),
        "missing_field_strategy": "keep_placeholder",
    }
    print(run(demo_input))
