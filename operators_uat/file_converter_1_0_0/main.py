# -*- coding: utf-8 -*-

from typing import Any, Dict

from core import FileConverterError, convert_file
from log import logger
from response import ResponseCode, ResponseMessage, ResMsg
from storage_service import StorageServiceError

_ALLOWED_INPUT_FORMATS = ("base64", "url", "storage", "local_path")


def _validate_inputs(inputs: Dict[str, Any]):
    """参数校验，返回规范化后的参数字典。校验失败返回错误信息字符串。"""
    file_data = str(inputs.get("file_data") or "").strip()
    if not file_data:
        return "file_data 不能为空"

    input_format = str(inputs.get("input_format") or "base64").strip()
    if input_format not in _ALLOWED_INPUT_FORMATS:
        return f"input_format 必须是 {', '.join(_ALLOWED_INPUT_FORMATS)} 之一，当前: {input_format}"

    storage_service = inputs.get("storage_service")
    if input_format == "storage":
        if not storage_service or not isinstance(storage_service, dict):
            return "input_format=storage 时 storage_service 必须为非空对象"
        for key in ("endpoint", "access_key", "secret_key", "bucket_name"):
            if not str(storage_service.get(key) or "").strip():
                return f"storage_service.{key} 不能为空"

    max_file_size_mb = inputs.get("max_file_size_mb", 50)
    if not isinstance(max_file_size_mb, int) or max_file_size_mb < 1 or max_file_size_mb > 500:
        return "max_file_size_mb 必须为 1-500 之间的整数"

    file_name = str(inputs.get("file_name") or "").strip()

    return {
        "file_data": file_data,
        "input_format": input_format,
        "file_name": file_name,
        "storage_service": storage_service if isinstance(storage_service, dict) else None,
        "max_file_size_mb": max_file_size_mb,
    }


def run(inputs: Dict[str, Any]) -> Dict[str, Any]:
    """算子统一入口函数。"""
    resp = ResMsg(data={})

    try:
        # 1. 参数校验
        params = _validate_inputs(inputs)
        if isinstance(params, str):
            logger.warning("file_converter 参数校验失败: %s", params)
            resp.update(code=ResponseCode.PARAM_FAIL, msg=f"{ResponseMessage.PARAM_FAIL}: {params}", data={})
            return resp.data

        logger.info(
            "file_converter 开始执行: file_name=%s, input_format=%s",
            params["file_name"] or "unknown",
            params["input_format"],
        )

        # 2. 文件获取 + 编码
        try:
            result = convert_file(
                file_data=params["file_data"],
                input_format=params["input_format"],
                storage_service=params["storage_service"],
                max_file_size_mb=params["max_file_size_mb"],
                file_name=params["file_name"],
            )
        except StorageServiceError as exc:
            detail = f"{exc.message}: {exc.detail}" if exc.detail != exc.message else exc.message
            if exc.code == ResponseCode.PARAM_FAIL:
                logger.warning("文件输入校验失败: %s", detail)
                resp.update(code=ResponseCode.PARAM_FAIL, msg=f"{ResponseMessage.PARAM_FAIL}: {detail}", data={})
            else:
                logger.exception("文件获取失败")
                resp.update(code=ResponseCode.BUSINESS_FAIL, msg=f"{ResponseMessage.BUSINESS_FAIL}: {detail}", data={})
            return resp.data
        except FileConverterError as exc:
            logger.warning("文件转换失败: %s", exc)
            msg_prefix = ResponseMessage.PARAM_FAIL if exc.code == ResponseCode.PARAM_FAIL else ResponseMessage.BUSINESS_FAIL
            resp.update(code=exc.code, msg=f"{msg_prefix}: {exc}", data={})
            return resp.data

        logger.info("file_converter 执行成功: file_name=%s, file_size=%d", result["file_name"], result["file_size"])
        resp.update(code=ResponseCode.SUCCESS, msg=ResponseMessage.SUCCESS, data=result)
        return resp.data

    except Exception as exc:
        logger.exception("file_converter 未预期异常")
        resp.update(code=ResponseCode.BUSINESS_FAIL, msg=f"{ResponseMessage.BUSINESS_FAIL}: {exc!s}", data={})
        return resp.data


if __name__ == "__main__":
    import json
    import os

    _current_dir = os.path.dirname(os.path.abspath(__file__))

    demo_cases = [
        {
            "case_name": "对象存储文件转换",
            "inputs": {
                "file_data": "file_parsing/sample.pdf",
                "input_format": "storage",
                "file_name": "sample.pdf",
                "storage_service": {
                    "endpoint": "http://obs.sh-dev.oshxccloud.spdbdev.com",
                    "access_key": "QICGDX0MGFEYQTLNHZSB",
                    "secret_key": "aAhzOtn7wS7Jd9aeuI2b49aXblR0iYij3Dph0XmN",
                    "bucket_name": "znwd-kf-bucket-uat",
                    "secure": False
                }
            }
        },
        {
            "case_name": "Base64 往返测试",
            "inputs": {
                "file_data": "SGVsbG8gV29ybGQ=",
                "input_format": "base64",
                "file_name": "test.txt",
            },
        },
    ]

    for case in demo_cases:
        print(f"\n===== {case['case_name']} =====")
        result = run(case["inputs"])
        if result.get("code") == 200 and result.get("data", {}).get("file_data"):
            display = dict(result)
            display["data"] = dict(display["data"])
            display["data"]["file_data"] = display["data"]["file_data"][:80] + "..."
            print(json.dumps(display, ensure_ascii=False, indent=2))
        else:
            print(json.dumps(result, ensure_ascii=False, indent=2))
