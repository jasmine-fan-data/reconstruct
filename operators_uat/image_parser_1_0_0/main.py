# -*- coding: utf-8 -*-

import json
from typing import Any, Dict

from core import parse_image
from log import logger
from response import (
    ImageParserError,
    ParamValidationError,
    ResponseCode,
    ResponseMessage,
    ResMsg,
)
from storage_service import (
    StorageServiceError,
    download_file,
    validate_local_path,
    validate_public_url,
)

_ALLOWED_INPUT_FORMATS = ("base64", "url", "storage", "local_path")
_ALLOWED_IMAGE_MODES = ("auto", "document", "general")
_MAX_IMAGE_SIZE = 20 * 1024 * 1024  # 20MB


def _storage_error_detail(exc: StorageServiceError) -> str:
    if exc.detail and exc.detail != exc.message:
        return f"{exc.message}: {exc.detail}"
    return exc.message


def _validate_inputs(inputs: Dict[str, Any]) -> Dict[str, Any]:
    """输入参数校验，返回规范化后的参数字典。校验失败抛出 ParamValidationError。"""
    file_data = str(inputs.get("file_data") or "").strip()
    if not file_data:
        raise ParamValidationError(ResponseMessage.PARAM_FAIL, param_name="file_data", detail="不能为空")

    input_format = str(inputs.get("input_format") or "").strip()
    if not input_format:
        raise ParamValidationError(ResponseMessage.PARAM_FAIL, param_name="input_format", detail="不能为空")
    if input_format not in _ALLOWED_INPUT_FORMATS:
        raise ParamValidationError(
            ResponseMessage.PARAM_FAIL,
            param_name="input_format",
            detail=f"必须是 {', '.join(_ALLOWED_INPUT_FORMATS)} 之一，当前: {input_format}",
        )
    if input_format == "url":
        try:
            file_data = validate_public_url(file_data)
        except StorageServiceError as exc:
            raise ParamValidationError(
                ResponseMessage.PARAM_FAIL,
                param_name="file_data",
                detail=_storage_error_detail(exc),
            ) from exc
    elif input_format == "local_path":
        try:
            file_data = validate_local_path(file_data)
        except StorageServiceError as exc:
            raise ParamValidationError(
                ResponseMessage.PARAM_FAIL,
                param_name="file_data",
                detail=_storage_error_detail(exc),
            ) from exc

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

    # llm_service 必填
    llm_service = inputs.get("llm_service")
    if not llm_service or not isinstance(llm_service, dict):
        raise ParamValidationError(
            ResponseMessage.PARAM_FAIL,
            param_name="llm_service",
            detail="image_parser 的 llm_service 始终必填",
        )
    for key in ("base_url", "api_key", "model_name"):
        if not str(llm_service.get(key) or "").strip():
            raise ParamValidationError(
                ResponseMessage.PARAM_FAIL,
                param_name=f"llm_service.{key}",
                detail="不能为空",
            )

    image_mode = str(inputs.get("image_mode") or "auto").strip()
    if image_mode not in _ALLOWED_IMAGE_MODES:
        raise ParamValidationError(
            ResponseMessage.PARAM_FAIL,
            param_name="image_mode",
            detail=f"必须是 {', '.join(_ALLOWED_IMAGE_MODES)} 之一，当前: {image_mode}",
        )

    file_name = str(inputs.get("file_name") or "").strip()

    return {
        "file_data": file_data,
        "input_format": input_format,
        "file_name": file_name,
        "storage_service": storage_service if isinstance(storage_service, dict) else None,
        "llm_service": {
            "base_url": str(llm_service.get("base_url", "")).strip(),
            "api_key": str(llm_service.get("api_key", "")).strip(),
            "model_name": str(llm_service.get("model_name", "")).strip(),
        },
        "image_mode": image_mode,
    }


def run(inputs: Dict[str, Any]) -> Dict[str, Any]:
    """算子统一入口函数。"""
    resp = ResMsg(data={})

    try:
        params = _validate_inputs(inputs)

        logger.info(
            "image_parser 开始执行: file_name=%s, input_format=%s, image_mode=%s",
            params["file_name"] or "unknown",
            params["input_format"],
            params["image_mode"],
        )

        # 1. 获取图片字节
        try:
            raw = download_file(params["file_data"], params["input_format"], params["storage_service"])
        except StorageServiceError as e:
            logger.exception("获取图片文件失败")
            resp.update(
                code=ResponseCode.FILE_DOWNLOAD_ERROR,
                msg=f"{ResponseMessage.FILE_DOWNLOAD_ERROR}: {e.detail}",
                data={},
            )
            return resp.data

        if len(raw) > _MAX_IMAGE_SIZE:
            resp.update(
                code=ResponseCode.PARAM_FAIL,
                msg=f"图片文件过大({len(raw) / 1024 / 1024:.1f}MB)，超过{_MAX_IMAGE_SIZE // 1024 // 1024}MB限制",
                data={},
            )
            return resp.data

        # 2. 解析图片
        try:
            data = parse_image(
                raw,
                params["file_name"],
                llm_service=params["llm_service"],
                image_mode=params["image_mode"],
            )
        except ImageParserError as e:
            logger.exception("图片解析失败")
            resp.update(
                code=e.code,
                msg=f"{ResponseMessage.IMAGE_PARSE_ERROR}: {e}",
                data={},
            )
            return resp.data

        logger.info(
            "image_parser 执行成功: blocks=%d",
            len(data.get("blocks", [])),
        )
        resp.update(code=ResponseCode.SUCCESS, msg=ResponseMessage.SUCCESS, data=data)
        return resp.data

    except ParamValidationError as exc:
        logger.warning("image_parser 参数校验失败: %s", exc)
        resp.update(code=ResponseCode.PARAM_FAIL, msg=f"{ResponseMessage.PARAM_FAIL}: {exc}", data={})
        return resp.data

    except ImageParserError as exc:
        logger.error("image_parser 业务处理失败: %s", exc)
        resp.update(code=exc.code, msg=f"{ResponseMessage.BUSINESS_FAIL}: {exc}", data={})
        return resp.data

    except Exception as exc:
        logger.exception("image_parser 未预期异常")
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
            "case_name": "本地文件解析 (document mode)",
            "inputs": {
                "file_data": os.path.join(_current_dir, "sample.png"),
                "input_format": "local_path",
                "file_name": "sample.png",
                "image_mode": "document",
                "llm_service": {
                    "base_url": "http://msmpllm.spdb.com:8080/fsz66i/v1/chat/completions",
                    "api_key": "e0cd650077184e7f89be093055d3e785",
                    "model_name": "qwen25-vl"
                },
            },
        },
        {
            "case_name": "对象存储文件解析 (general mode)",
            "inputs": {
                "file_data": "file_parsing/sample.png",
                "input_format": "storage",
                "file_name": "sample.png",
                "image_mode": "general",
                "llm_service": {
                    "base_url": "http://msmpllm.spdb.com:8080/fsz66i/v1/chat/completions",
                    "api_key": "e0cd650077184e7f89be093055d3e785",
                    "model_name": "qwen25-vl"
                },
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
        if result["code"] == 200:
            data = result["data"]
            print(json.dumps(data, ensure_ascii=False, indent=2))
        else:
            print(json.dumps(result, ensure_ascii=False, indent=2))
