# -*- coding: utf-8 -*-
"""
对象存储服务模块

负责从对象存储下载文件，支持 MinIO/S3 兼容存储。
"""

import base64
from pathlib import Path
from typing import Dict, Any, Optional
from urllib.parse import urlparse

import requests

from log import logger

# 尝试导入 minio
try:
    from minio import Minio
    from minio.error import S3Error
    HAS_MINIO = True
except ImportError:
    HAS_MINIO = False
    logger.warning("minio 未安装，对象存储功能不可用")


class StorageServiceError(Exception):
    """对象存储服务异常"""

    def __init__(self, message: str, detail: Optional[str] = None):
        super().__init__(message)
        self.message = message
        self.detail = detail or message


def download_file(
    file_data: str,
    input_format: str,
    storage_service: Optional[Dict[str, Any]] = None
) -> bytes:
    """
    下载或解码文件内容

    Args:
        file_data: 文件数据（base64/url/storage路径/本地文件路径）
        input_format: 输入格式（base64/url/storage/local_path）
        storage_service: 对象存储服务配置（input_format=storage时必填）

    Returns:
        文件二进制数据

    Raises:
        StorageServiceError: 下载或解码失败
    """
    if input_format == "base64":
        try:
            return base64.b64decode(file_data)
        except Exception as e:
            raise StorageServiceError("Base64 解码失败", str(e))

    elif input_format == "url":
        return download_from_url(file_data)

    elif input_format == "storage":
        if not storage_service:
            raise StorageServiceError(
                "storage_service is required when input_format=storage"
            )
        return download_from_storage(file_data, storage_service)

    elif input_format == "local_path":
        return download_from_local_path(file_data)

    else:
        raise StorageServiceError(f"Unsupported input_format: {input_format}")


def download_from_url(file_url: str) -> bytes:
    """
    从 URL 下载文件

    Args:
        file_url: 文件 URL

    Returns:
        文件二进制数据

    Raises:
        StorageServiceError: 下载失败
    """
    try:
        logger.info(f"从 URL 下载文件: {file_url[:100]}...")
        response = requests.get(file_url, timeout=60)
        response.raise_for_status()
        logger.info(f"文件下载成功，大小: {len(response.content)} bytes")
        return response.content
    except requests.exceptions.RequestException as e:
        raise StorageServiceError("从 URL 下载文件失败", str(e))


def download_from_storage(
    file_path: str,
    storage_service: Dict[str, Any]
) -> bytes:
    """
    从对象存储下载文件

    Args:
        file_path: 文件在存储桶中的路径
        storage_service: 存储服务配置

    Returns:
        文件二进制数据

    Raises:
        StorageServiceError: 下载失败
    """
    endpoint = storage_service.get("endpoint", "").strip()
    access_key = storage_service.get("access_key", "").strip()
    secret_key = storage_service.get("secret_key", "").strip()
    bucket_name = storage_service.get("bucket_name", "").strip()
    secure = storage_service.get("secure", True)

    # 参数校验
    if not endpoint:
        raise StorageServiceError(
            "存储服务配置缺少 endpoint",
            "请在 storage_service.endpoint 中配置对象存储服务地址"
        )
    if not access_key:
        raise StorageServiceError(
            "存储服务配置缺少 access_key",
            "请在 storage_service.access_key 中配置访问密钥"
        )
    if not secret_key:
        raise StorageServiceError(
            "存储服务配置缺少 secret_key",
            "请在 storage_service.secret_key 中配置密钥"
        )
    if not bucket_name:
        raise StorageServiceError(
            "存储服务配置缺少 bucket_name",
            "请在 storage_service.bucket_name 中配置存储桶名称"
        )

    if not HAS_MINIO:
        raise StorageServiceError(
            "minio 未安装",
            "请安装 minio 库以启用对象存储功能: pip install minio"
        )

    return _download_with_minio(
        endpoint=endpoint,
        access_key=access_key,
        secret_key=secret_key,
        bucket_name=bucket_name,
        file_path=file_path,
        secure=secure
    )


def _download_with_minio(
    endpoint: str,
    access_key: str,
    secret_key: str,
    bucket_name: str,
    file_path: str,
    secure: bool = True
) -> bytes:
    """
    使用 MinIO SDK 从 S3 兼容存储下载文件

    Args:
        endpoint: 存储服务地址
        access_key: 访问密钥
        secret_key: 密钥
        bucket_name: 存储桶名称
        file_path: 文件路径
        secure: 是否使用 HTTPS

    Returns:
        文件二进制数据

    Raises:
        StorageServiceError: 下载失败
    """
    try:
        # 解析 endpoint，移除协议前缀（MinIO SDK 不需要协议）
        parsed = urlparse(endpoint)
        if parsed.scheme in ("http", "https"):
            endpoint_host = parsed.netloc
        else:
            endpoint_host = endpoint

        if not endpoint_host or endpoint_host.strip() == "":
            raise StorageServiceError(
                "存储服务 endpoint 解析失败",
                f"无法从 '{endpoint}' 中解析出有效的主机地址"
            )

        logger.debug(f"MinIO endpoint: 原始='{endpoint}', 解析后='{endpoint_host}', secure={secure}")

        # 创建 MinIO 客户端
        minio_client = Minio(
            endpoint=endpoint_host,
            access_key=access_key,
            secret_key=secret_key,
            secure=secure
        )

        logger.info(f"从对象存储下载文件: bucket={bucket_name}, path={file_path}")

        # 下载文件
        response = minio_client.get_object(bucket_name, file_path)
        data = response.read()
        response.close()
        response.release_conn()

        logger.info(f"文件下载成功，大小: {len(data)} bytes")
        return data

    except S3Error as e:
        raise StorageServiceError(
            f"存储服务错误: {e.code}",
            e.message
        )
    except Exception as e:
        raise StorageServiceError("从对象存储下载文件失败", str(e))


def download_from_local_path(file_path: str) -> bytes:
    """
    从本地文件路径读取文件。

    Args:
        file_path: 本地文件绝对路径或相对路径

    Returns:
        文件二进制数据

    Raises:
        StorageServiceError: 读取失败
    """
    try:
        path = Path(file_path).expanduser()
        if not path.is_file():
            raise StorageServiceError("本地文件不存在", f"未找到文件: {file_path}")

        data = path.read_bytes()
        logger.info(f"从本地路径读取文件成功: {path}, 大小: {len(data)} bytes")
        return data
    except StorageServiceError:
        raise
    except Exception as e:
        raise StorageServiceError("从本地路径读取文件失败", str(e))
