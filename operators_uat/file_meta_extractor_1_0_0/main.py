# -*- coding: utf-8 -*-

import base64
from typing import Any, Dict, Union

from core import extract_metadata
from log import logger
from response import ResponseCode, ResponseMessage, ResMsg


def _validate_inputs(inputs: Dict[str, Any]) -> Union[Dict[str, str], str]:
    """参数校验。返回规范化后的参数字典，失败时返回错误信息。"""
    if not isinstance(inputs, dict):
        return "inputs 必须为对象"

    file_data = inputs.get("file_data")
    if not isinstance(file_data, str):
        return "file_data 必须为字符串"

    normalized_file_data = "".join(file_data.split())
    if not normalized_file_data:
        return "file_data 不能为空"

    file_name = inputs.get("file_name", "")
    if file_name is None:
        file_name = ""
    elif not isinstance(file_name, str):
        return "file_name 必须为字符串"

    return {
        "file_data": normalized_file_data,
        "file_name": file_name.strip(),
    }


def run(inputs: Dict[str, Any]) -> Dict[str, Any]:
    """算子统一入口函数。"""
    resp = ResMsg(data={})

    try:
        # 1. 参数校验
        params = _validate_inputs(inputs)
        if isinstance(params, str):
            logger.warning("file_meta_extractor 参数校验失败: %s", params)
            resp.update(code=ResponseCode.PARAM_FAIL, msg=f"{ResponseMessage.PARAM_FAIL}: {params}", data={})
            return resp.data

        file_data = params["file_data"]
        file_name = params["file_name"]

        logger.info("file_meta_extractor 开始执行: file_name=%s", file_name or "unknown")

        # 2. Base64 解码
        try:
            file_bytes = base64.b64decode(file_data, validate=True)
        except Exception as exc:
            logger.exception("Base64 解码失败")
            resp.update(
                code=ResponseCode.PARAM_FAIL,
                msg=f"{ResponseMessage.PARAM_FAIL}: {ResponseMessage.BASE64_DECODE_ERROR}: {exc!s}",
                data={},
            )
            return resp.data

        # 3. 元信息提取
        result = extract_metadata(file_bytes, file_name)

        logger.info(
            "file_meta_extractor 执行成功: file_category=%s, mime_type=%s",
            result.get("file_category"),
            result.get("mime_type"),
        )
        resp.update(code=ResponseCode.SUCCESS, msg=ResponseMessage.SUCCESS, data=result)
        return resp.data

    except Exception as exc:
        logger.exception("file_meta_extractor 未预期异常")
        resp.update(
            code=ResponseCode.BUSINESS_FAIL,
            msg=f"{ResponseMessage.BUSINESS_FAIL}: {exc!s}",
            data={},
        )
        return resp.data


if __name__ == "__main__":
    import json
    import os

    _current_dir = os.path.dirname(os.path.abspath(__file__))

    # 读取 pdf_parser 的 sample.pdf 用于测试
    sample_pdf_path = os.path.join(_current_dir, "..", "pdf_parser_1_0_0", "sample.pdf")

    demo_cases = [
        {
            "case_name": "PDF 文件元信息提取",
            "inputs": {
                "file_data": "",  # will be filled below
                "file_name": "sample.pdf",
            },
            "source_file": sample_pdf_path,
        },
    ]

    # 加载文件并填充 base64 数据
    for case in demo_cases:
        source_file = case.pop("source_file", None)
        if source_file and os.path.isfile(source_file):
            with open(source_file, "rb") as f:
                case["inputs"]["file_data"] = base64.b64encode(f.read()).decode("utf-8")
        else:
            case["inputs"]["file_data"] = "SGVsbG8gV29ybGQ="

    for case in demo_cases:
        print(f"\n===== {case['case_name']} =====")
        result = run(case["inputs"])
        print(json.dumps(result, ensure_ascii=False, indent=2))
