# -*- coding: utf-8 -*-

import json
import xml.etree.ElementTree as ET
from typing import Any, Dict

from log import logger
from response import ResponseCode, ResponseMessage, ResMsg
from core import SUPPORTED_TRANSFORM_TYPES, transform


def _parse_transform_config(transform_config_raw: Any) -> Dict[str, Any]:
    """将 transform_config 字符串解析为字典，空或非法时返回 {}。"""
    if transform_config_raw is None:
        return {}
    if isinstance(transform_config_raw, dict):
        return transform_config_raw
    s = str(transform_config_raw).strip()
    if not s:
        return {}
    try:
        return json.loads(s)
    except json.JSONDecodeError:
        return {}


def run(inputs: Dict[str, Any]) -> Dict[str, Any]:
    """
    数据转换算子统一入口，输入输出与 operator.yml 一致。
    返回格式仅含 code、msg、data 三字段，与规范一致。
    """
    resp = ResMsg()
    try:
        input_data = inputs.get("input_data")
        if input_data is None:
            logger.error("data_transformer 参数校验失败：input_data 不能为空")
            resp.update(
                code=ResponseCode.PARAM_FAIL,
                msg=ResponseMessage.PARAM_FAIL + ": input_data 不能为空",
                data={},
            )
            return resp.data
        input_data = str(input_data)

        transform_type = inputs.get("transform_type")
        if not transform_type:
            logger.error("data_transformer 参数校验失败：transform_type 不能为空")
            resp.update(
                code=ResponseCode.PARAM_FAIL,
                msg=ResponseMessage.PARAM_FAIL + ": transform_type 不能为空",
                data={},
            )
            return resp.data
        transform_type = str(transform_type).strip()
        if transform_type not in SUPPORTED_TRANSFORM_TYPES:
            logger.error("data_transformer 参数校验失败：transform_type 不支持")
            resp.update(
                code=ResponseCode.PARAM_FAIL,
                msg=ResponseMessage.PARAM_FAIL + ": transform_type 不支持",
                data={},
            )
            return resp.data

        config = _parse_transform_config(inputs.get("transform_config"))

        logger.info(f"data_transformer start, transform_type={transform_type}, input_len={len(input_data)}")

        output_data = transform(input_data, transform_type, config)
        resp.update(
            code=ResponseCode.SUCCESS,
            msg=ResponseMessage.SUCCESS,
            data={"output_data": output_data},
        )
        return resp.data

    except (ValueError, json.JSONDecodeError) as e:
        logger.exception("data_transformer 转换失败")
        resp.update(
            code=ResponseCode.BUSINESS_FAIL,
            msg=ResponseMessage.BUSINESS_FAIL + ": " + str(e),
            data={},
        )
        return resp.data

    except ET.ParseError as e:
        logger.exception("data_transformer XML 解析失败")
        resp.update(
            code=ResponseCode.BUSINESS_FAIL,
            msg=ResponseMessage.BUSINESS_FAIL + ": XML 解析失败",
            data={},
        )
        return resp.data

    except Exception as e:
        logger.exception("data_transformer run() 内发生业务异常")
        resp.update(
            code=ResponseCode.BUSINESS_FAIL,
            msg=ResponseMessage.BUSINESS_FAIL + ": " + str(e),
            data={},
        )
        return resp.data


if __name__ == "__main__":
    test_cases = [
        {
            "desc": "str_to_json",
            "inputs": {
                "input_data": '{"a":1,"b":"中文"}',
                "transform_type": "str_to_json",
                "transform_config": '{"indent": 2, "ensure_ascii": false}',
            },
        },
        {
            "desc": "base64_encode",
            "inputs": {
                "input_data": "hello",
                "transform_type": "base64_encode",
                "transform_config": "{}",
            },
        },
    ]
    for case in test_cases:
        print(f"\n[{case['desc']}]")
        result = run(case["inputs"])
        print(json.dumps(result, ensure_ascii=False, indent=2))
