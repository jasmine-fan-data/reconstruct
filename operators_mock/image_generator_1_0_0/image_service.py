# -*- coding: utf-8 -*-
"""
图像生成服务调用模块

负责调用图像生成 API（兼容 OpenAI DALL-E 风格接口），
支持解析返回的 url 或 base64 数据。
"""

import requests
from typing import Dict, Any, List, Optional

from log import logger


class ImageServiceError(Exception):
    """图像生成服务异常"""

    def __init__(self, message: str, detail: Optional[str] = None):
        super().__init__(message)
        self.message = message
        self.detail = detail or message


def call_image_generation(
    image_service: Dict[str, Any],
    prompt: str,
    style: str = "default",
    resolution: str = "512x512",
    num_images: int = 1,
    response_format: str = "url",
    num_inference_steps: int = None
) -> List[Dict[str, Any]]:
    """
    调用图像生成 API

    Args:
        image_service: 图像服务配置，包含 base_url, api_key, model_name
        prompt: 图像描述文本
        style: 图像风格
        resolution: 输出分辨率 (如 "512x512", "1024x768")
        num_images: 生成图像数量
        response_format: 响应格式，"url" 或 "b64_json"
        num_inference_steps: 推理步数（可选，用于控制生成质量）

    Returns:
        List[Dict]: 生成的图像列表，每个元素包含:
            - url: 图像URL（response_format为url时）
            - b64_json: Base64编码数据（response_format为b64_json时）
            - revised_prompt: 优化后的提示词（如有）

    Raises:
        ImageServiceError: 图像生成服务调用失败
    """
    base_url = image_service.get("base_url")
    api_key = image_service.get("api_key")
    model_name = image_service.get("model_name")

    if not base_url:
        raise ImageServiceError("图像服务配置缺少 base_url")
    if not api_key:
        raise ImageServiceError("图像服务配置缺少 api_key")
    if not model_name:
        raise ImageServiceError("图像服务配置缺少 model_name")

    # 确保 URL 格式正确
    url = base_url.rstrip("/")
    if not url.endswith("/images/generations"):
        url = url + "/images/generations" if url.endswith("/v1") else url

    headers = {
        "Authorization": f"Bearer {api_key}",
        "Content-Type": "application/json"
    }

    # 构建风格增强的提示词
    enhanced_prompt = _enhance_prompt_with_style(prompt, style)

    # 解析分辨率
    size = resolution if "x" in resolution else "512x512"

    # 构建请求体（OpenAI DALL-E 风格）
    payload = {
        "model": model_name,
        "prompt": enhanced_prompt,
        "n": num_images,
        "size": size,
        "response_format": response_format
    }

    # 如果指定了推理步数，添加到请求中
    if num_inference_steps is not None:
        payload["num_inference_steps"] = num_inference_steps

    logger.info(f"调用图像生成服务: model={model_name}, size={size}, n={num_images}")

    try:
        response = requests.post(
            url,
            json=payload,
            headers=headers,
            timeout=120  # 图像生成可能需要较长时间
        )

        if response.status_code != 200:
            error_msg = f"图像生成服务返回错误: HTTP {response.status_code}"
            try:
                error_detail = response.json().get("error", {}).get("message", response.text)
            except Exception:
                error_detail = response.text
            logger.error(f"{error_msg}, detail: {error_detail}")
            raise ImageServiceError(error_msg, error_detail)

        result = response.json()
        images_data = result.get("data", [])

        if not images_data:
            raise ImageServiceError("图像生成服务返回数据为空")

        logger.info(f"图像生成成功，共 {len(images_data)} 张图像")
        return images_data

    except requests.exceptions.Timeout:
        error_msg = "图像生成服务请求超时"
        logger.error(error_msg)
        raise ImageServiceError(error_msg, "请求超时，请稍后重试")

    except requests.exceptions.ConnectionError as e:
        error_msg = "图像生成服务连接失败"
        logger.error(f"{error_msg}: {e}")
        raise ImageServiceError(error_msg, str(e))

    except requests.exceptions.RequestException as e:
        error_msg = "图像生成服务请求异常"
        logger.error(f"{error_msg}: {e}")
        raise ImageServiceError(error_msg, str(e))


def _enhance_prompt_with_style(prompt: str, style: str) -> str:
    """
    根据风格增强提示词

    Args:
        prompt: 原始提示词
        style: 图像风格

    Returns:
        str: 增强后的提示词
    """
    style_prompts = {
        "default": "",
        "diagram": ", in a clean diagram style with clear labels and annotations",
        "flowchart": ", as a professional flowchart with clear steps and arrows",
        "realistic": ", in a photorealistic style with high detail",
        "illustration": ", as a modern digital illustration with vibrant colors",
        "sketch": ", as a hand-drawn sketch style with pencil strokes"
    }

    style_suffix = style_prompts.get(style, "")
    if style_suffix:
        return prompt.strip() + style_suffix

    return prompt
