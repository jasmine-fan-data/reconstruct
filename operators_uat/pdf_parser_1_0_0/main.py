# -*- coding: utf-8 -*-

import json
import re
from typing import Any, Dict, Tuple

from core import parse_pdf_document
from log import logger
from response import ResMsg, ResponseCode, ResponseMessage
from storage_service import download_file

PAGE_RANGE_RE = re.compile(r"^[\d,\-\s]+$")


def _validate(inputs: Dict[str, Any]) -> Tuple[bool, str]:
    file_data = inputs.get("file_data")
    if not file_data:
        return False, "file_data is required"

    input_format = inputs.get("input_format")
    if input_format not in {"base64", "url", "storage", "local_path"}:
        return False, "input_format must be one of: base64, url, storage, local_path"

    storage_service = inputs.get("storage_service")
    if input_format == "storage":
        if not isinstance(storage_service, dict):
            return False, "storage_service is required when input_format=storage"
        for field in ("endpoint", "access_key", "secret_key", "bucket_name"):
            if not storage_service.get(field):
                return False, f"storage_service.{field} is required"

    ocr_mode = inputs.get("ocr_mode", "auto")
    if ocr_mode not in {"off", "auto", "force"}:
        return False, "ocr_mode must be one of: off, auto, force"

    llm_service = inputs.get("llm_service")
    if ocr_mode != "off":
        if not isinstance(llm_service, dict):
            return False, "llm_service is required when ocr_mode is auto or force"
        for field in ("base_url", "api_key", "model_name"):
            if not llm_service.get(field):
                return False, f"llm_service.{field} is required"

    page_range = inputs.get("page_range", "all")
    if not isinstance(page_range, str):
        return False, "page_range must be a string"
    if page_range.strip().lower() != "all" and not PAGE_RANGE_RE.match(page_range):
        return False, f"page_range format invalid: {page_range}"

    render_dpi = inputs.get("render_dpi", 200)
    if not isinstance(render_dpi, int) or render_dpi < 50 or render_dpi > 600:
        return False, "render_dpi must be an integer between 50 and 600"

    vl_max_pages = inputs.get("vl_max_pages", 0)
    if not isinstance(vl_max_pages, int) or vl_max_pages < 0:
        return False, "vl_max_pages must be an integer greater than or equal to 0"

    return True, ""


def run(inputs: Dict[str, Any]) -> Dict[str, Any]:
    """pdf_parser 算子入口。"""

    resp = ResMsg(data={})
    try:
        is_valid, error_msg = _validate(inputs)
        if not is_valid:
            logger.error(f"Parameter validation failed: {error_msg}")
            resp.update(
                code=ResponseCode.PARAM_FAIL,
                msg=f"{ResponseMessage.PARAM_FAIL}: {error_msg}",
                data={},
            )
            return resp.data

        file_data = inputs.get("file_data", "")
        input_format = inputs.get("input_format", "")
        file_name = inputs.get("file_name", "")
        storage_service = inputs.get("storage_service")
        llm_service = inputs.get("llm_service")
        ocr_mode = inputs.get("ocr_mode", "auto")
        page_range = inputs.get("page_range", "all")
        render_dpi = inputs.get("render_dpi", 200)
        vl_max_pages = inputs.get("vl_max_pages", 0)

        logger.info(
            f"Starting PDF parse for file: {file_name or 'unknown'}, "
            f"format: {input_format}, page_range: {page_range}, ocr_mode: {ocr_mode}"
        )

        try:
            pdf_bytes = download_file(
                file_data=file_data,
                input_format=input_format,
                storage_service=storage_service,
            )
        except Exception as exc:
            logger.exception("Failed to get file content")
            resp.update(
                code=ResponseCode.FILE_DOWNLOAD_ERROR,
                msg=f"{ResponseMessage.FILE_DOWNLOAD_ERROR}: {exc}",
                data={},
            )
            return resp.data

        try:
            result_data = parse_pdf_document(
                pdf_bytes=pdf_bytes,
                llm_service=llm_service,
                ocr_mode=ocr_mode,
                file_name=file_name,
                page_range=page_range,
                render_dpi=render_dpi,
                vl_max_pages=vl_max_pages,
            )
        except ValueError as exc:
            logger.exception("Invalid page range while parsing PDF")
            resp.update(
                code=ResponseCode.INVALID_PAGE_RANGE,
                msg=f"{ResponseMessage.INVALID_PAGE_RANGE}: {exc}",
                data={},
            )
            return resp.data
        except Exception as exc:
            logger.exception("Failed to parse PDF")
            resp.update(
                code=ResponseCode.PDF_PARSE_ERROR,
                msg=f"{ResponseMessage.PDF_PARSE_ERROR}: {exc}",
                data={},
            )
            return resp.data

        resp.update(code=ResponseCode.SUCCESS, msg=ResponseMessage.SUCCESS, data=result_data)
        return resp.data
    except Exception as exc:
        logger.exception("Unexpected error in pdf_parser run()")
        resp.update(
            code=ResponseCode.BUSINESS_FAIL,
            msg=f"{ResponseMessage.BUSINESS_FAIL}: {exc}",
            data={},
        )
        return resp.data


if __name__ == "__main__":
    import os
    _current_dir = os.path.dirname(os.path.abspath(__file__))

    demo_input = {
        # "file_data": os.path.join(_current_dir, "sample.pdf"),
        # "input_format": "local_path",
        "file_data": "file_parsing/sample.pdf",
        "input_format": "storage",
        "file_name": "sample.pdf",
        "ocr_mode": "off",
        "page_range": "1-2",
        "render_dpi": 200,
        "vl_max_pages": 0,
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
    }
    print(json.dumps(run(demo_input), ensure_ascii=False, indent=2))
