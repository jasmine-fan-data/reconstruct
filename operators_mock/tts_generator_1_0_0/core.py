# -*- coding: utf-8 -*-
"""
核心编排逻辑模块

负责协调 TTS 服务和对象存储服务，完成整体业务流程编排。
"""

import time
import base64
from datetime import datetime
from typing import Dict, Any

from log import logger
from tts_service import call_tts_generation, TTSServiceError
from storage_service import (
    upload_audio_from_bytes,
    save_audio_to_file,
    StorageServiceError
)
from response import ResponseCode, ResponseMessage


MAX_TEXT_LENGTH = 2000

# Mock 模式开关：设置为 True 时，直接返回 mock 音频数据，不调用真实的 TTS 服务
ENABLE_MOCK = True

# Mock 音频数据（一个简短的 MP3 音频的 base64 编码）
MOCK_AUDIO_BASE64 = (
    "//uQRAAAAWMSLwUIYAAsYkXgoQwAEaYLWfkWgAI0wWs/ItAAAG84AA0WAgAAAAAAabwAAA"
    "AAAAAAAAAAAAAAAAAAAAAAAAAAAAAA//uQZAUAB1WI0PZugAAAAAoQwAAAEk3nRd2qAAAAACi"
    "DgAAAAAAABCqEEQRLCgwpBGMlJkIz8jKhGvj4kicjKygkKSi0kKyqjKSouSqmjqyqqqyq"
    "qqqyqqqyqqqyqqqyqqqyqqqyqqqyqqqyqqqyqqqyqqqyqqqyqqqyqqqyqqqy//sQxAADgn"
    "AQSqQjCCAYqAAADG1AvRUjJ+gM/AK9Iv/wvAAK9Iv8L/ACvSL/C/wAryi/wv8AK8o//sRRA"
    "AAcAAAAKAAAACgAAAAEAAgAAAAEABgAAQAAAACgAAAAAAABAAAAACAAQAAA"
)


def generate_speech(
    text: str,
    tts_service: Dict[str, Any],
    storage_service: Dict[str, Any] = None,
    voice: str = "alloy",
    speed: float = 1.0,
    output_format: str = "url"
) -> Dict[str, Any]:
    """
    核心业务流程编排：生成语音并根据输出格式处理

    Args:
        text: 待转换的文本
        tts_service: TTS 服务配置
        storage_service: 对象存储服务配置（output_format为url时必填）
        voice: 语音角色
        speed: 语速倍率
        output_format: 输出格式（url/base64/file）

    Returns:
        Dict: 包含 audio_data 和 generation_info 的结果

    Raises:
        TTSServiceError: TTS 服务调用失败
        StorageServiceError: 存储上传失败
        ValueError: 参数验证失败
    """
    start_time = time.time()

    # Mock 模式：直接返回预设的音频数据，不调用真实 TTS 服务
    if ENABLE_MOCK:
        logger.info(f"[MOCK模式] 跳过真实 TTS 服务调用，直接返回 mock 音频数据")
        return _generate_mock_speech(
            text=text,
            tts_service=tts_service,
            voice=voice,
            speed=speed,
            output_format=output_format,
            storage_service=storage_service
        )

    # 验证文本长度
    text_length = len(text)
    if text_length > MAX_TEXT_LENGTH:
        error_msg = f"输入文本长度超过限制。当前长度：{text_length} 字符，最大长度：{MAX_TEXT_LENGTH} 字符"
        logger.error(error_msg)
        raise ValueError(error_msg)

    if not text or not text.strip():
        raise ValueError("输入文本不能为空")

    logger.info(f"开始语音合成: text_length={text_length}, voice={voice}, speed={speed}, output_format={output_format}")

    # 调用 TTS 服务生成音频
    audio_data = call_tts_generation(
        tts_service=tts_service,
        text=text,
        voice=voice,
        speed=speed
    )

    # 处理生成结果
    audio_result = _process_audio_result(
        audio_data=audio_data,
        text=text,
        output_format=output_format,
        storage_service=storage_service
    )

    # 计算耗时
    duration_ms = int((time.time() - start_time) * 1000)

    # 估算音频时长（假设平均语速下，每个字符约 150ms）
    # 实际应该从音频文件中解析获取，这里简化处理
    estimated_duration_ms = int(len(text) * 150 / speed)

    # 组装生成信息
    generation_info = {
        "model": tts_service.get("model", ""),
        "voice": voice,
        "speed": speed,
        "total_duration_ms": estimated_duration_ms,
        "segment_count": 1,
        "text_length": text_length,
        "created_at": datetime.utcnow().strftime("%Y-%m-%dT%H:%M:%SZ"),
        "duration_ms": duration_ms
    }

    logger.info(f"语音合成完成，耗时 {duration_ms}ms")

    return {
        "audio_data": [audio_result],
        "generation_info": generation_info
    }


def _process_audio_result(
    audio_data: bytes,
    text: str,
    output_format: str,
    storage_service: Dict[str, Any] = None
) -> Dict[str, Any]:
    """
    处理音频结果

    Args:
        audio_data: 音频二进制数据
        text: 原始文本
        output_format: 期望的输出格式
        storage_service: 存储服务配置

    Returns:
        Dict: 处理后的音频结果

    Raises:
        StorageServiceError: 上传失败
    """
    result = {
        "audio_url": "",
        "audio_base64": "",
        "audio_file": "",
        "audio_format": "mp3",
        "duration_ms": 0,  # 这里简化处理，实际应该解析音频获取时长
        "text_segment": text,
        "segment_index": 0
    }

    if output_format == "base64":
        # 直接返回 base64 数据
        result["audio_base64"] = base64.b64encode(audio_data).decode("utf-8")
        logger.info("音频以 base64 格式返回")

    elif output_format == "url":
        # 需要上传到对象存储
        if not storage_service:
            raise StorageServiceError("输出格式为 url 但未配置对象存储服务")

        audio_path = upload_audio_from_bytes(
            storage_service=storage_service,
            audio_data=audio_data,
            audio_format="mp3"
        )
        result["audio_url"] = audio_path
        logger.info(f"音频已上传到对象存储，路径: {audio_path}")

    elif output_format == "file":
        # 保存到本地文件
        audio_file = save_audio_to_file(
            audio_data=audio_data,
            audio_format="mp3"
        )
        result["audio_file"] = audio_file
        logger.info(f"音频已保存到本地文件: {audio_file}")

    else:
        raise ValueError(f"不支持的输出格式: {output_format}")

    return result


def _generate_mock_speech(
    text: str,
    tts_service: Dict[str, Any],
    voice: str,
    speed: float,
    output_format: str,
    storage_service: Dict[str, Any] = None
) -> Dict[str, Any]:
    """
    生成 mock 语音数据（用于测试环境）

    Args:
        text: 待转换的文本
        tts_service: TTS 服务配置
        voice: 语音角色
        speed: 语速倍率
        output_format: 输出格式
        storage_service: 存储服务配置

    Returns:
        Dict: 包含 audio_data 和 generation_info 的 mock 结果
    """
    text_length = len(text)
    estimated_duration_ms = int(text_length * 150 / speed)

    # 构建 audio_result
    audio_result = {
        "audio_url": "",
        "audio_base64": "",
        "audio_file": "",
        "audio_format": "mp3",
        "duration_ms": estimated_duration_ms,
        "text_segment": text,
        "segment_index": 0
    }

    # 根据 output_format 填充对应字段
    if output_format == "base64":
        audio_result["audio_base64"] = MOCK_AUDIO_BASE64
        logger.info("[MOCK] 返回 base64 格式音频")

    elif output_format == "url":
        # Mock 模式下直接返回一个假的路径
        audio_result["audio_url"] = f"generated/audio/mock_{int(time.time())}.mp3"
        logger.info("[MOCK] 返回 mock 音频路径")

    elif output_format == "file":
        audio_result["audio_file"] = f"/tmp/mock_audio_{int(time.time())}.mp3"
        logger.info("[MOCK] 返回 mock 音频文件路径")

    # 组装生成信息
    generation_info = {
        "model": tts_service.get("model", "mock_model"),
        "voice": voice,
        "speed": speed,
        "total_duration_ms": estimated_duration_ms,
        "segment_count": 1,
        "text_length": text_length,
        "created_at": datetime.utcnow().strftime("%Y-%m-%dT%H:%M:%SZ"),
        "duration_ms": 0
    }

    logger.info(f"[MOCK] 语音合成完成（模拟）")

    return {
        "audio_data": [audio_result],
        "generation_info": generation_info
    }
