# -*- coding: utf-8 -*-
"""
核心编排逻辑模块

负责协调图像生成服务和对象存储服务，完成整体业务流程编排。
"""

import time
from datetime import datetime
from typing import Dict, Any, List

from log import logger
from image_service import call_image_generation, ImageServiceError
from storage_service import (
    upload_image_from_base64,
    upload_image_from_url,
    StorageServiceError
)


def generate_images(
    prompt: str,
    image_service: Dict[str, Any],
    storage_service: Dict[str, Any] = None,
    messages: List[Dict[str, Any]] = None,
    style: str = "default",
    resolution: str = "512x512",
    output_format: str = "url",
    num_images: int = 1,
    num_inference_steps: int = None
) -> Dict[str, Any]:
    """
    核心业务流程编排：生成图像并根据输出格式处理

    Args:
        prompt: 图像描述文本
        image_service: 图像生成服务配置
        storage_service: 对象存储服务配置（output_format为url时必填）
        messages: 历史对话消息（用于上下文理解）
        style: 图像风格
        resolution: 输出分辨率
        output_format: 输出格式（url/base64）
        num_images: 生成图像数量
        num_inference_steps: 推理步数（可选，用于控制生成质量）

    Returns:
        Dict: 包含 images 和 generation_info 的结果

    Raises:
        ImageServiceError: 图像生成失败
        StorageServiceError: 存储上传失败
    """
    start_time = time.time()

    # 如果有历史消息，可以结合上下文增强提示词
    enhanced_prompt = _enhance_prompt_with_context(prompt, messages)

    # 根据 output_format 决定调用图像服务时的响应格式
    # 如果 output_format 为 url，先获取 base64 或 url，然后上传到自定义存储
    # 这里统一先请求 url 格式（大多数服务默认返回临时 url）
    api_response_format = "url"  # 或 "b64_json"

    logger.info(f"开始生成图像: prompt={prompt[:50]}..., style={style}, resolution={resolution}")

    # 调用图像生成服务
    raw_images = call_image_generation(
        image_service=image_service,
        prompt=enhanced_prompt,
        style=style,
        resolution=resolution,
        num_images=num_images,
        response_format=api_response_format,
        num_inference_steps=num_inference_steps
    )

    # 处理生成结果
    images = []
    for idx, img_data in enumerate(raw_images):
        image_result = _process_image_result(
            img_data=img_data,
            output_format=output_format,
            storage_service=storage_service,
            index=idx
        )
        images.append(image_result)

    # 计算耗时
    duration_ms = int((time.time() - start_time) * 1000)

    # 组装生成信息
    generation_info = {
        "model": image_service.get("model_name", ""),
        "style": style,
        "resolution": resolution,
        "created_at": datetime.utcnow().strftime("%Y-%m-%dT%H:%M:%SZ"),
        "duration_ms": duration_ms
    }

    logger.info(f"图像生成完成，共 {len(images)} 张，耗时 {duration_ms}ms")

    return {
        "images": images,
        "generation_info": generation_info
    }


def _enhance_prompt_with_context(
    prompt: str,
    messages: List[Dict[str, Any]] = None
) -> str:
    """
    结合历史对话上下文增强提示词

    Args:
        prompt: 原始提示词
        messages: 历史对话消息

    Returns:
        str: 增强后的提示词
    """
    if not messages:
        return prompt

    # 提取最近的对话上下文
    context_parts = []
    for msg in messages[-3:]:  # 最多取最近3轮
        role = msg.get("role", "")
        content = msg.get("content", "")
        if role == "user":
            context_parts.append(f"用户问: {content}")
        elif role == "assistant":
            context_parts.append(f"回答: {content}")

    if context_parts:
        context_text = "; ".join(context_parts)
        return f"基于以下对话背景生成图像 - {context_text}。具体要求: {prompt}"

    return prompt


def _process_image_result(
    img_data: Dict[str, Any],
    output_format: str,
    storage_service: Dict[str, Any] = None,
    index: int = 0
) -> Dict[str, Any]:
    """
    处理单张图像结果

    Args:
        img_data: 图像生成服务返回的单张图像数据
        output_format: 期望的输出格式
        storage_service: 存储服务配置
        index: 图像索引

    Returns:
        Dict: 处理后的图像结果

    Raises:
        StorageServiceError: 上传失败
    """
    # 获取原始数据
    raw_url = img_data.get("url", "")
    raw_b64 = img_data.get("b64_json", "")
    revised_prompt = img_data.get("revised_prompt", "")

    # 推断图像格式（默认 png）
    image_format = "png"
    if raw_url:
        if ".jpg" in raw_url or ".jpeg" in raw_url:
            image_format = "jpg"
        elif ".webp" in raw_url:
            image_format = "webp"

    result = {
        "image_path": "",
        "image_base64": "",
        "image_format": image_format,
        "revised_prompt": revised_prompt
    }

    if output_format == "base64":
        # 直接返回 base64 数据
        if raw_b64:
            result["image_base64"] = raw_b64
        elif raw_url:
            # 如果服务返回的是 url，需要下载后转 base64
            result["image_base64"] = _download_and_encode_base64(raw_url)
        logger.info(f"图像 {index + 1} 以 base64 格式返回")

    elif output_format == "url":
        # 需要上传到对象存储
        if not storage_service:
            raise StorageServiceError("输出格式为 url 但未配置对象存储服务")

        if raw_b64:
            # 从 base64 上传
            image_url = upload_image_from_base64(
                storage_service=storage_service,
                base64_data=raw_b64,
                image_format=image_format
            )
        elif raw_url:
            # 从 URL 下载后上传
            image_url = upload_image_from_url(
                storage_service=storage_service,
                image_url=raw_url,
                image_format=image_format
            )
        else:
            raise StorageServiceError("图像生成服务未返回有效数据")

        result["image_path"] = image_url
        logger.info(f"图像 {index + 1} 已上传到对象存储: {image_url}")

    return result


def _download_and_encode_base64(url: str) -> str:
    """
    下载图像并转换为 base64

    Args:
        url: 图像 URL

    Returns:
        str: Base64 编码的图像数据
    """
    import base64
    import requests

    try:
        response = requests.get(url, timeout=60)
        if response.status_code == 200:
            return base64.b64encode(response.content).decode("utf-8")
        else:
            logger.error(f"下载图像失败: HTTP {response.status_code}")
            return ""
    except Exception as e:
        logger.error(f"下载图像失败: {e}")
        return ""
