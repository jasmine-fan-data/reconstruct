# -*- coding: utf-8 -*-

import json
from typing import Dict, Any, List

from log import logger
from response import ResMsg, ResponseCode, ResponseMessage

from core import parse_image, file_to_base64


def validate_input_params(inputs: Dict[str, Any]) -> str:
    """
    输入参数校验
    :param inputs: 输入参数字典
    :return: 校验结果提示（空字符串表示校验通过）
    """
    # 校验必填参数
    if not inputs.get("image_data"):
        return "image_data不能为空"

    if not inputs.get("input_format"):
        return "input_format必须指定"

    # 校验image_service配置
    image_service = inputs.get("image_service", {})
    if not all([image_service.get("base_url"), image_service.get("api_key"), image_service.get("model_name")]):
        return "image_service需包含base_url、api_key、model_name"

    # 校验storage_service配置
    storage_service = inputs.get("storage_service", {})
    required_storage_keys = ["endpoint", "access_key", "secret_key", "bucket_name", "image_path", "secure"]
    if not all([storage_service.get(key) for key in required_storage_keys]):
        return "storage_service配置不完整，缺少必要字段"

    return ""


def run(inputs: Dict[str, Any]):
    """
    图片解析算子对外统一入口
    :param inputs: 输入参数字典
    :return: 标准响应结构
    """
    resp = ResMsg()
    try:
        # 1. 参数校验
        validate_msg = validate_input_params(inputs)
        if validate_msg:
            resp.update(
                code=ResponseCode.PARAM_FAIL,
                msg=f"参数校验失败：{validate_msg}",
                data={}
            )
            return resp.data

        # 2. 提取参数
        image_data = inputs.get("image_data")
        parse_type = inputs.get("parse_type", [{"parsetype": "text_extract"}])
        input_format = inputs.get("input_format")
        image_service = inputs.get("image_service")
        storage_service = inputs.get("storage_service")

        # 3. 执行图片解析
        parse_result = parse_image(
            image_data=image_data,
            parse_type=parse_type,
            input_format=input_format,
            image_service=image_service,
            storage_service=storage_service
        )

        # 4. 组装成功响应
        resp.update(
            code=ResponseCode.SUCCESS,
            msg=ResponseMessage.SUCCESS,
            data=parse_result
        )
        return resp.data

    except Exception:
        logger.exception("图片解析算子执行异常")
        resp.update(
            code=ResponseCode.BUSINESS_FAIL,
            msg=ResponseMessage.BUSINESS_FAIL,
            data={}
        )
        return resp.data


if __name__ == "__main__":
    # base_64 = file_to_base64('img.png', with_prefix=True)
    base_64 = "https://sf-maas-uat-prod.oss-cn-shanghai.aliyuncs.com/dog.png"
    # 测试用例
    demo_input = {
        "image_data": base_64,
        "parse_type": [
            {"parsetype": "general_summary"},
            {"parsetype": "text_extract"},
            {"parsetype": "table_extract"}
        ],
        "input_format": "base64",
        "image_service": {
            "base_url": "https://api.siliconflow.cn/v1/chat/completions",
            "api_key": "sk-piejpyvjrgkgqvfyggniqrfvdgicejhubzqxqhfezopbdyxm",
            "model_name": "deepseek-ai/DeepSeek-OCR"
        },
        "storage_service": {
            "endpoint": "https://s3.cn-north-1.amazonaws.com.cn",
            "access_key": "your-access-key",
            "secret_key": "your-secret-key",
            "bucket_name": "znwd-images",
            "image_path": "completion/images/",
            "secure": True
        }
    }

    # 执行测试
    result = run(demo_input)
    print(json.dumps(result, ensure_ascii=False, indent=2))
