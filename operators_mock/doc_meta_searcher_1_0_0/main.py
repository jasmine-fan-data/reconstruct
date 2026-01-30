# -*- coding: utf-8 -*-

import json
from typing import Dict, Any

from log import logger
from response import ResMsg, ResponseCode, ResponseMessage
from core import build_mock_data


def _has_required_inputs(inputs: Dict[str, Any]) -> bool:
    """
    校验必填参数是否存在。

    Args:
        inputs: 算子输入参数
    """
    fn_name = inputs.get("fn_name")
    state_args = inputs.get("state_args")
    goldendb_config = inputs.get("goldendb_config")
    return bool(fn_name and state_args and goldendb_config)


def run(inputs: Dict[str, Any]):
    """
    文档元信息查询算子 mock 入口。

    Args:
        inputs: 输入参数字典

    Returns:
        标准响应结构（code/msg/data）
    """
    resp = ResMsg()
    try:
        if not _has_required_inputs(inputs):
            logger.error("参数校验失败：fn_name/state_args/goldendb_config 缺失")
            resp.update(
                code=ResponseCode.PARAM_FAIL,
                msg=ResponseMessage.PARAM_FAIL,
                data={}
            )
            return resp.data

        fn_name = inputs.get("fn_name")
        data = build_mock_data(fn_name)

        resp.update(
            code=ResponseCode.SUCCESS,
            msg=ResponseMessage.SUCCESS,
            data=data
        )
        return resp.data

    except ValueError as exc:
        logger.error(str(exc))
        resp.update(
            code=ResponseCode.PARAM_FAIL,
            msg=str(exc),
            data={}
        )
        return resp.data
    except Exception:
        logger.exception("run() 内发生业务异常")
        resp.update(
            code=ResponseCode.BUSINESS_FAIL,
            msg=ResponseMessage.BUSINESS_FAIL,
            data={}
        )
        return resp.data


if __name__ == "__main__":
    demo_input = {
        "messages": [
            {
                "role": "user",
                "content": "帮我查一下数智普惠专栏在2025年有哪些行业类的文档？",
            }
        ],
        "fn_name": "list_knowledge_by_category",
        "state_args": {
            "brand_prefix": "数智普惠",
            "department": "总行普惠金融部",
            "start_time": "2025-01-01",
            "end_time": "2025-12-31",
            "file_type": ".docx",
            "knowledge_base_id": "66da7a5d-8151-4938-951a-683989135606",
        },
        "category_args": {
            "category": "行业",
            "limit": 3,
        },
        "goldendb_config": {
            "host": "21.36.14.105",
            "port": 8888,
            "database": "applet_backend",
            "user": "kep",
            "password": "a2VwQDEyMzQ1Ng==",
            "password_is_base64": True,
        },
    }

    result = run(demo_input)
    print(json.dumps(result, ensure_ascii=False, indent=2))
