# -*- coding: utf-8 -*-
"""file_converter 核心逻辑：文件获取、大小校验、Base64 编码。"""

import base64
from typing import Any, Dict, Optional
from urllib.parse import urlparse

from log import logger
from storage_service import download_file


class FileConverterError(Exception):
    """file_converter 业务异常。"""

    def __init__(self, message: str, code: int = 400):
        self.message = message
        self.code = code
        super().__init__(message)


def convert_file(
    file_data: str,
    input_format: str,
    storage_service: Optional[Dict[str, Any]] = None,
    max_file_size_mb: int = 50,
    file_name: str = "",
) -> Dict[str, Any]:
    """获取文件并转为 Base64 编码。

    Args:
        file_data: 文件数据（Base64字符串/URL/存储路径/本地路径）
        input_format: 输入格式（base64/url/storage/local_path）
        storage_service: 对象存储配置
        max_file_size_mb: 最大文件大小限制（MB）
        file_name: 文件名

    Returns:
        包含 file_data（Base64编码）、file_name、file_size 的字典

    Raises:
        StorageServiceError: 文件获取失败
        FileConverterError: 文件大小超限
    """
    # 1. 获取二进制数据
    raw_bytes = download_file(file_data, input_format, storage_service)

    # 2. 大小校验
    max_bytes = max_file_size_mb * 1024 * 1024
    if len(raw_bytes) > max_bytes:
        actual_mb = len(raw_bytes) / 1024 / 1024
        raise FileConverterError(f"文件大小({actual_mb:.1f}MB)超过限制({max_file_size_mb}MB)", code=400)

    # 3. Base64 标准化编码
    encoded = base64.b64encode(raw_bytes).decode("utf-8")

    # 4. 文件名提取
    resolved_name = file_name or _extract_filename(file_data, input_format)

    logger.info(
        "file_converter 转换完成: file_name=%s, input_format=%s, size=%d bytes",
        resolved_name or "unknown",
        input_format,
        len(raw_bytes),
    )

    return {
        "file_data": encoded,
        "file_name": resolved_name,
        "file_size": len(raw_bytes),
    }


def _extract_filename(file_data: str, input_format: str) -> str:
    """从 URL 或存储路径中提取文件名。"""
    if input_format == "url":
        parsed = urlparse(file_data)
        path = parsed.path
        if path and "/" in path:
            return path.rsplit("/", 1)[-1]
        return path if path else ""
    elif input_format == "storage":
        if file_data and "/" in file_data:
            return file_data.rsplit("/", 1)[-1]
        return file_data if file_data else ""
    return ""
