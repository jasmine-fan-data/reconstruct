# -*- coding: utf-8 -*-
"""
文生图算子入口模块

提供 run() 函数作为统一入口，负责参数校验和异常捕获，
确保所有错误在算子内部处理，不向外部抛出异常。
"""

import json
from typing import Dict, Any

from log import logger
from response import ResMsg, ResponseCode, ResponseMessage
from core import generate_images
from image_service import ImageServiceError
from storage_service import StorageServiceError


# 有效的风格选项
VALID_STYLES = {"default", "diagram", "flowchart", "realistic", "illustration", "sketch"}

# 有效的分辨率选项
VALID_RESOLUTIONS = {"256x256", "512x512", "1024x1024", "1024x768", "768x1024"}

# 有效的输出格式
VALID_OUTPUT_FORMATS = {"url", "base64"}

# 有效的推理步数范围（1-100）
MIN_INFERENCE_STEPS = 1
MAX_INFERENCE_STEPS = 100


def run(inputs: Dict[str, Any]) -> Dict[str, Any]:
    """
    文生图算子统一入口

    根据自然语言指令生成符合语义描述的图像内容，支持上传至对象存储或返回 base64 格式。

    Args:
        inputs: 输入参数字典，包含：
            - prompt (str, 必填): 图像描述文本
            - messages (list, 可选): 历史对话消息
            - style (str, 可选): 图像风格，默认 "default"
            - resolution (str, 可选): 输出分辨率，默认 "512x512"
            - output_format (str, 可选): 输出格式，默认 "url"
            - num_images (int, 可选): 生成图像数量，默认 1
            - num_inference_steps (int, 可选): 推理步数，默认 None（使用模型默认值）
            - image_service (dict, 必填): 图像生成服务配置
            - storage_service (dict, 条件必填): 对象存储服务配置

    Returns:
        Dict: 标准响应结构
            {
                "code": 200,
                "msg": "请求成功",
                "data": {
                    "images": [...],
                    "generation_info": {...}
                }
            }
    """
    resp = ResMsg()

    try:
        # ========== 参数校验 ==========
        validation_error = _validate_inputs(inputs)
        if validation_error:
            resp.update(
                code=ResponseCode.PARAM_FAIL,
                msg=ResponseMessage.PARAM_FAIL,
                data={
                    "error_type": "PARAM_VALIDATION_ERROR",
                    "error_detail": validation_error
                }
            )
            return resp.data

        # ========== 提取参数 ==========
        prompt = inputs.get("prompt")
        messages = inputs.get("messages", [])
        style = inputs.get("style", "default")
        resolution = inputs.get("resolution", "512x512")
        output_format = inputs.get("output_format", "url")
        num_images = inputs.get("num_images", 1)
        num_inference_steps = inputs.get("num_inference_steps")
        image_service = inputs.get("image_service", {})
        storage_service = inputs.get("storage_service")

        # ========== 调用核心逻辑 ==========
        result = generate_images(
            prompt=prompt,
            image_service=image_service,
            storage_service=storage_service,
            messages=messages,
            style=style,
            resolution=resolution,
            output_format=output_format,
            num_images=num_images,
            num_inference_steps=num_inference_steps
        )

        resp.update(
            code=ResponseCode.SUCCESS,
            msg=ResponseMessage.SUCCESS,
            data=result
        )
        return resp.data

    except ImageServiceError as e:
        logger.error(f"图像生成服务错误: {e.message}, detail: {e.detail}")
        resp.update(
            code=ResponseCode.IMAGE_SERVICE_FAIL,
            msg=ResponseMessage.IMAGE_SERVICE_FAIL,
            data={
                "error_type": "IMAGE_SERVICE_ERROR",
                "error_detail": e.detail
            }
        )
        return resp.data

    except StorageServiceError as e:
        logger.error(f"对象存储服务错误: {e.message}, detail: {e.detail}")
        resp.update(
            code=ResponseCode.STORAGE_SERVICE_FAIL,
            msg=ResponseMessage.STORAGE_SERVICE_FAIL,
            data={
                "error_type": "STORAGE_SERVICE_ERROR",
                "error_detail": e.detail
            }
        )
        return resp.data

    except Exception as e:
        logger.exception("run() 内发生未知异常")
        resp.update(
            code=ResponseCode.BUSINESS_FAIL,
            msg=ResponseMessage.BUSINESS_FAIL,
            data={
                "error_type": "UNKNOWN_ERROR",
                "error_detail": str(e)
            }
        )
        return resp.data


def _validate_inputs(inputs: Dict[str, Any]) -> str:
    """
    校验输入参数

    Args:
        inputs: 输入参数字典

    Returns:
        str: 错误信息，如果校验通过则返回空字符串
    """
    # 校验 prompt（必填）
    prompt = inputs.get("prompt")
    if not prompt or not isinstance(prompt, str) or not prompt.strip():
        return "参数 prompt 不能为空"

    # 校验 image_service（必填）
    image_service = inputs.get("image_service")
    if not image_service or not isinstance(image_service, dict):
        return "参数 image_service 不能为空"

    # 校验 image_service 内部字段
    if not image_service.get("base_url"):
        return "image_service.base_url 不能为空"
    if not image_service.get("api_key"):
        return "image_service.api_key 不能为空"
    if not image_service.get("model_name"):
        return "image_service.model_name 不能为空"

    # 校验 style（可选，但必须在有效范围内）
    style = inputs.get("style", "default")
    if style not in VALID_STYLES:
        return f"参数 style 无效，有效值为: {', '.join(VALID_STYLES)}"

    # 校验 resolution（可选，但必须在有效范围内）
    resolution = inputs.get("resolution", "512x512")
    if resolution not in VALID_RESOLUTIONS:
        return f"参数 resolution 无效，有效值为: {', '.join(VALID_RESOLUTIONS)}"

    # 校验 output_format（可选，但必须在有效范围内）
    output_format = inputs.get("output_format", "url")
    if output_format not in VALID_OUTPUT_FORMATS:
        return f"参数 output_format 无效，有效值为: {', '.join(VALID_OUTPUT_FORMATS)}"

    # 校验 num_images（可选，1-4范围）
    num_images = inputs.get("num_images", 1)
    if not isinstance(num_images, int) or num_images < 1 or num_images > 4:
        return "参数 num_images 必须为 1-4 之间的整数"

    # 校验 num_inference_steps（可选，1-100范围）
    num_inference_steps = inputs.get("num_inference_steps")
    if num_inference_steps is not None:
        if not isinstance(num_inference_steps, int):
            return "参数 num_inference_steps 必须为整数"
        if num_inference_steps < MIN_INFERENCE_STEPS or num_inference_steps > MAX_INFERENCE_STEPS:
            return f"参数 num_inference_steps 必须为 {MIN_INFERENCE_STEPS}-{MAX_INFERENCE_STEPS} 之间的整数"

    # 当 output_format 为 url 时，storage_service 必填
    if output_format == "url":
        storage_service = inputs.get("storage_service")
        if not storage_service or not isinstance(storage_service, dict):
            return "当 output_format 为 url 时，storage_service 不能为空"

        # 校验 storage_service 内部必填字段
        if not storage_service.get("endpoint"):
            return "storage_service.endpoint 不能为空"
        if not storage_service.get("access_key"):
            return "storage_service.access_key 不能为空"
        if not storage_service.get("secret_key"):
            return "storage_service.secret_key 不能为空"
        if not storage_service.get("bucket_name"):
            return "storage_service.bucket_name 不能为空"

    # 校验 messages（可选，但如果提供必须是数组）
    messages = inputs.get("messages")
    if messages is not None and not isinstance(messages, list):
        return "参数 messages 必须是数组类型"

    return ""


if __name__ == "__main__":
    # 测试示例
    demo_input = {
        "prompt": "请生成一张银行贷款审批流程的示意图，包含申请、审核、放款三个主要步骤",
        "messages": [
            {
                "role": "user",
                "content": "贷款审批流程是怎样的？"
            },
            {
                "role": "assistant",
                "content": "贷款审批流程主要包括：1. 客户提交申请材料；2. 银行进行资质审核；3. 审批通过后放款。"
            }
        ],
        "style": "flowchart",
        "resolution": "1024x768",
        "output_format": "url",
        "num_images": 1,
        "num_inference_steps": 50,
        "image_service": {
            "base_url": "https://api.siliconflow.cn/v1/images/generations",
            "api_key": "sk-piejpyvjrgkgqvfyggniqrfvdgicejhubzqxqhfezopbdyxm",
            "model_name": "Qwen/Qwen-Image"
        },
        "storage_service": {
            "endpoint": "https://172.18.132.71:9000",
            "access_key": "minioadmin",
            "secret_key": "transwarp123",
            "bucket_name": "znwd",
            "images_path": "images",
            "secure": False
        }
    }

    result = run(demo_input)
    print(json.dumps(result, ensure_ascii=False, indent=2))
