# -*- coding: utf-8 -*-
"""
TTS 服务调用模块

负责调用 TTS API（兼容 OpenAI Audio API 格式），
支持返回 MP3 格式音频数据。
"""

import requests
from typing import Dict, Any

from log import logger


class TTSServiceError(Exception):
    """TTS 服务异常"""

    def __init__(self, message: str, detail: str = None):
        super().__init__(message)
        self.message = message
        self.detail = detail or message


def call_tts_generation(
    tts_service: Dict[str, Any],
    text: str,
    voice: str = "alloy",
    speed: float = 1.0
) -> bytes:
    """
    调用 TTS API 生成语音

    Args:
        tts_service: TTS 服务配置，包含 base_url, api_key, model
        text: 待转换的文本
        voice: 语音角色
        speed: 语速倍率

    Returns:
        bytes: MP3 格式的音频二进制数据

    Raises:
        TTSServiceError: TTS 服务调用失败
    """
    base_url = tts_service.get("base_url")
    api_key = tts_service.get("api_key")
    model = tts_service.get("model")

    if not base_url:
        raise TTSServiceError("TTS 服务配置缺少 base_url")
    if not api_key:
        raise TTSServiceError("TTS 服务配置缺少 api_key")
    if not model:
        raise TTSServiceError("TTS 服务配置缺少 model")

    # 确保 URL 格式正确
    url = base_url.rstrip("/")

    headers = {
        "Authorization": f"Bearer {api_key}",
        "Content-Type": "application/json"
    }

    # 构建请求体（OpenAI Audio API 风格）
    payload = {
        "model": model,
        "input": text,
        "voice": voice,
        "speed": speed,
        "response_format": "mp3"
    }

    logger.info(f"调用 TTS 服务: model={model}, voice={voice}, speed={speed}, text_length={len(text)}")

    try:
        response = requests.post(
            url,
            json=payload,
            headers=headers,
            timeout=60  # TTS 生成可能需要较长时间
        )

        if response.status_code != 200:
            error_msg = f"TTS 服务返回错误: HTTP {response.status_code}"
            try:
                error_detail = response.json().get("error", {}).get("message", response.text)
            except Exception:
                error_detail = response.text
            logger.error(f"{error_msg}, detail: {error_detail}")
            raise TTSServiceError(error_msg, error_detail)

        # 返回音频二进制数据
        audio_data = response.content
        logger.info(f"TTS 生成成功，音频大小: {len(audio_data)} 字节")
        return audio_data

    except requests.exceptions.Timeout:
        error_msg = "TTS 服务请求超时"
        logger.error(error_msg)
        raise TTSServiceError(error_msg, "请求超时，请稍后重试")

    except requests.exceptions.ConnectionError as e:
        error_msg = "TTS 服务连接失败"
        logger.error(f"{error_msg}: {e}")
        raise TTSServiceError(error_msg, str(e))

    except requests.exceptions.RequestException as e:
        error_msg = "TTS 服务请求异常"
        logger.error(f"{error_msg}: {e}")
        raise TTSServiceError(error_msg, str(e))
