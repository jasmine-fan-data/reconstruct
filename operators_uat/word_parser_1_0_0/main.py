# -*- coding: utf-8 -*-

import json
from typing import Any, Dict

from core import parse_word_document
from log import logger
from response import (
    ParamValidationError,
    ResponseCode,
    ResponseMessage,
    ResMsg,
    WordParserError,
)
from storage_service import StorageServiceError, download_file


def _validate(inputs: Dict[str, Any]) -> Dict[str, Any]:
    """输入参数校验，返回规范化后的参数字典。校验失败抛出 ParamValidationError。"""
    file_data = str(inputs.get("file_data") or "").strip()
    if not file_data:
        raise ParamValidationError(ResponseMessage.PARAM_FAIL, param_name="file_data", detail="不能为空")

    input_format = str(inputs.get("input_format") or "").strip()
    if not input_format:
        raise ParamValidationError(ResponseMessage.PARAM_FAIL, param_name="input_format", detail="不能为空")

    allowed_formats = ("base64", "url", "storage", "local_path")
    if input_format not in allowed_formats:
        raise ParamValidationError(
            ResponseMessage.PARAM_FAIL,
            param_name="input_format",
            detail=f"必须是 {', '.join(allowed_formats)} 之一，当前: {input_format}",
        )

    storage_service = inputs.get("storage_service")
    if input_format == "storage":
        if not storage_service or not isinstance(storage_service, dict):
            raise ParamValidationError(
                ResponseMessage.PARAM_FAIL,
                param_name="storage_service",
                detail="input_format=storage 时必须为非空对象",
            )
        for key in ("endpoint", "access_key", "secret_key", "bucket_name"):
            if not str(storage_service.get(key) or "").strip():
                raise ParamValidationError(
                    ResponseMessage.PARAM_FAIL,
                    param_name=f"storage_service.{key}",
                    detail="不能为空",
                )

    inc = inputs.get("include_headers_footers")
    if inc is not None and not isinstance(inc, bool):
        raise ParamValidationError(
            ResponseMessage.PARAM_FAIL,
            param_name="include_headers_footers",
            detail="必须为布尔类型",
        )

    file_name = str(inputs.get("file_name") or "").strip()
    if file_name and not file_name.lower().endswith(".docx"):
        raise ParamValidationError(
            ResponseMessage.PARAM_FAIL,
            param_name="file_name",
            detail="必须以 .docx 结尾",
        )

    return {
        "file_data": file_data,
        "input_format": input_format,
        "file_name": file_name,
        "storage_service": storage_service if isinstance(storage_service, dict) else None,
        "include_headers_footers": bool(inc) if inc is not None else False,
    }


def run(inputs: Dict[str, Any]) -> Dict[str, Any]:
    """算子统一入口函数。"""
    resp = ResMsg(data={})

    try:
        params = _validate(inputs)

        logger.info(
            "word_parser 开始执行: file_name=%s, input_format=%s",
            params["file_name"] or "unknown",
            params["input_format"],
        )

        try:
            raw = download_file(params["file_data"], params["input_format"], params["storage_service"])
        except StorageServiceError as e:
            logger.exception("获取 Word 文件失败")
            resp.update(
                code=ResponseCode.FILE_DOWNLOAD_ERROR,
                msg=f"{ResponseMessage.FILE_DOWNLOAD_ERROR}: {e.detail}",
                data={},
            )
            return resp.data

        try:
            data = parse_word_document(
                raw,
                params["file_name"],
                include_headers_footers=params["include_headers_footers"],
            )
        except Exception as e:
            logger.exception("Word 解析失败")
            resp.update(
                code=ResponseCode.WORD_PARSE_ERROR,
                msg=f"{ResponseMessage.WORD_PARSE_ERROR}: {e!s}",
                data={},
            )
            return resp.data

        logger.info(
            "word_parser 执行成功: blocks=%d",
            len(data.get("blocks", [])),
        )
        resp.update(code=ResponseCode.SUCCESS, msg=ResponseMessage.SUCCESS, data=data)
        return resp.data

    except ParamValidationError as exc:
        logger.warning("word_parser 参数校验失败: %s", exc)
        resp.update(code=ResponseCode.PARAM_FAIL, msg=f"{ResponseMessage.PARAM_FAIL}: {exc}", data={})
        return resp.data

    except WordParserError as exc:
        logger.error("word_parser 业务处理失败: %s", exc)
        resp.update(code=exc.code, msg=f"{ResponseMessage.BUSINESS_FAIL}: {exc}", data={})
        return resp.data

    except Exception as exc:
        logger.exception("word_parser 未预期异常")
        resp.update(
            code=ResponseCode.BUSINESS_FAIL,
            msg=f"{ResponseMessage.BUSINESS_FAIL}: {exc!s}",
            data={},
        )
        return resp.data


if __name__ == "__main__":
    import os
    _current_dir = os.path.dirname(os.path.abspath(__file__))

    demo_cases = [
        {
            "case_name": "本地文件解析（基础）",
            "inputs": {
                "file_data": os.path.join(_current_dir, "sample.docx"),
                "input_format": "local_path",
                "file_name": "sample.docx",
                "include_headers_footers": False,
            },
        },
        {
            "case_name": "存储服务文件解析（含页眉页脚）",
            "inputs": {
                "file_data": "file_parsing/sample.docx",
                "input_format": "storage",
                "file_name": "sample.docx",
                "include_headers_footers": True,
                "storage_service": {
                    "endpoint": "http://obs.sh-dev.oshxccloud.spdbdev.com",
                    "access_key": "QICGDX0MGFEYQTLNHZSB",
                    "secret_key": "aAhzOtn7wS7Jd9aeuI2b49aXblR0iYij3Dph0XmN",
                    "bucket_name": "znwd-kf-bucket-uat",
                    "secure": False
                }
            },
        },
    ]

    for case in demo_cases:
        print(f"\n===== {case['case_name']} =====")
        result = run(case["inputs"])
        print(json.dumps(result, ensure_ascii=False, indent=2))
        if result["code"] == 200:
            data = result["data"]
            parse_info = data["parse_info"]
            blocks = data["blocks"]
            views = data["views"]
            print(f"解析器: {parse_info['parser_name']}, 块数: {len(blocks)}")
            print(f"plain_text 前200字:\n{views['plain_text'][:200]}")
            print(f"reading_markdown 前200字:\n{views['reading_markdown'][:200]}")
        else:
            print(json.dumps(result, ensure_ascii=False, indent=2))
