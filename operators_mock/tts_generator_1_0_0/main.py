# -*- coding: utf-8 -*-
"""
文本转语音算子主入口

接收外部请求，参数校验，调用核心业务逻辑，返回标准响应。
"""
import json
import traceback
from typing import Dict, Any

from log import logger
from core import generate_speech
from response import (
    ResMsg,
    ResponseCode,
    ResponseMessage
)


def run(input_data: Dict[str, Any]) -> Dict[str, Any]:
    """
    算子主入口函数

    Args:
        input_data: 输入参数字典，包含:
            - text: 待转换的文本（必填）
            - voice: 语音角色（可选，默认 alloy）
            - speed: 语速倍率（可选，默认 1.0）
            - output_format: 输出格式（可选，默认 url）
            - tts_service: TTS 服务配置（必填）
            - storage_service: 对象存储服务配置（output_format为url时必填）

    Returns:
        Dict: 标准响应字典，包含:
            - code: 状态码
            - msg: 响应消息
            - data: 响应数据（包含 audio_data 和 generation_info）
    """
    response = ResMsg()

    try:
        # 参数校验
        validation_result = _validate_input(input_data)
        if validation_result is not True:
            response.update(
                code=ResponseCode.PARAM_FAIL,
                msg=ResponseMessage.PARAM_FAIL
            )
            response.add_field("error_detail", validation_result)
            logger.warning(f"参数校验失败: {validation_result}")
            return response.data

        # 提取参数
        text = input_data.get("text", "")
        voice = input_data.get("voice", "alloy")
        speed = input_data.get("speed", 1.0)
        output_format = input_data.get("output_format", "url")
        tts_service = input_data.get("tts_service", {})
        storage_service = input_data.get("storage_service")

        # 参数类型转换
        try:
            speed = float(speed)
        except (ValueError, TypeError):
            speed = 1.0

        # 调用核心业务逻辑
        result = generate_speech(
            text=text,
            tts_service=tts_service,
            storage_service=storage_service,
            voice=voice,
            speed=speed,
            output_format=output_format
        )

        # 成功响应
        response.update(
            code=ResponseCode.SUCCESS,
            msg=ResponseMessage.SUCCESS,
            data=result
        )
        logger.info("语音合成成功")

        return response.data

    except ValueError as e:
        # 业务逻辑错误（如文本超长）
        error_msg = str(e)
        response.update(
            code=ResponseCode.TEXT_TOO_LONG,
            msg=ResponseMessage.TEXT_TOO_LONG
        )
        response.add_field("error", {
            "code": "TEXT_TOO_LONG",
            "message": error_msg
        })
        logger.warning(f"业务逻辑错误: {error_msg}")
        return response.data

    except Exception as e:
        # 未知错误
        error_msg = f"语音合成失败: {str(e)}"
        error_detail = traceback.format_exc()
        logger.error(f"{error_msg}\n{error_detail}")

        response.update(
            code=ResponseCode.BUSINESS_FAIL,
            msg=ResponseMessage.BUSINESS_FAIL
        )
        response.add_field("error", {
            "code": "TTS_GENERATION_FAILED",
            "message": error_msg,
            "detail": str(e)
        })
        return response.data


def _validate_input(input_data: Dict[str, Any]) -> bool | str:
    """
    输入参数校验

    Args:
        input_data: 输入参数字典

    Returns:
        True: 校验通过
        str: 校验失败错误信息
    """
    if not isinstance(input_data, dict):
        return "输入参数必须为字典类型"

    # 必填参数校验
    text = input_data.get("text")
    if not text or not isinstance(text, str):
        return "缺少必填参数 text 或参数类型错误"

    if not text.strip():
        return "text 参数不能为空"

    tts_service = input_data.get("tts_service")
    if not tts_service or not isinstance(tts_service, dict):
        return "缺少必填参数 tts_service 或参数类型错误"

    # tts_service 内部字段校验
    if not tts_service.get("base_url"):
        return "tts_service 缺少必填字段 base_url"
    if not tts_service.get("api_key"):
        return "tts_service 缺少必填字段 api_key"
    if not tts_service.get("model"):
        return "tts_service 缺少必填字段 model"

    # 可选参数校验
    output_format = input_data.get("output_format", "url")
    if output_format not in ["url", "base64", "file"]:
        return "output_format 参数值无效，必须为 url、base64 或 file"

    # 如果 output_format 为 url，storage_service 必填
    if output_format == "url":
        storage_service = input_data.get("storage_service")
        if not storage_service or not isinstance(storage_service, dict):
            return "output_format 为 url 时，必须提供 storage_service 参数"

        # storage_service 内部字段校验
        if not storage_service.get("endpoint"):
            return "storage_service 缺少必填字段 endpoint"
        if not storage_service.get("access_key"):
            return "storage_service 缺少必填字段 access_key"
        if not storage_service.get("secret_key"):
            return "storage_service 缺少必填字段 secret_key"
        if not storage_service.get("bucket_name"):
            return "storage_service 缺少必填字段 bucket_name"

    # voice 参数校验
    voice = input_data.get("voice", "alloy")
    valid_voices = ["alloy", "echo", "fable", "onyx", "nova", "shimmer"]
    if voice not in valid_voices:
        return f"voice 参数值无效，必须为 {', '.join(valid_voices)} 之一"

    # speed 参数校验
    speed = input_data.get("speed", 1.0)
    try:
        speed_float = float(speed)
        if not (0.25 <= speed_float <= 4.0):
            return "speed 参数必须在 0.25 到 4.0 之间"
    except (ValueError, TypeError):
        return "speed 参数必须为数字"

    return True


if __name__ == "__main__":
    # 测试用例
    test_input = {
        "text": "这是一个测试文本。",
        "voice": "alloy",
        "speed": 1.0,
        "output_format": "base64",
        "tts_service": {
            "base_url": "https://api.siliconflow.cn/v1/audio/speech",
            "api_key": "sk-bibcxvdaelzzexfguuawdlnqjuxypqcngibfzizqaetwqkcd",
            "model": "FunAudioLLM/CosyVoice2-0.5B"
        }
    }

    result = run(test_input)
    print("测试结果:")
    print(json.dumps(result, ensure_ascii=False, indent=2))
