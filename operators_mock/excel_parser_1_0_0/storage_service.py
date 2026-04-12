# -*- coding: utf-8 -*-
"""对象存储与文件输入：Base64、URL、MinIO 存储、本地文件路径下载。"""

import base64
import os
from typing import Any, Dict, Optional
from urllib.parse import urlparse

import requests
from minio import Minio
from minio.error import S3Error

from log import logger


class StorageServiceError(Exception):
    """对象存储或输入解析异常。"""

    def __init__(self, message: str, detail: Optional[str] = None):
        super().__init__(message)
        self.message = message
        self.detail = detail or message


def download_file(
    file_data: str,
    input_format: str,
    storage_service: Optional[Dict[str, Any]] = None,
) -> bytes:
    """根据 input_format 获取文件字节内容。"""
    if input_format == "base64":
        try:
            normalized = "".join(file_data.split())
            return base64.b64decode(normalized, validate=True)
        except Exception as e:
            raise StorageServiceError("Base64 解码失败", str(e))

    if input_format == "url":
        return _download_from_url(file_data)

    if input_format == "storage":
        if not storage_service:
            raise StorageServiceError("input_format=storage 时必须提供 storage_service")
        return _download_from_storage(file_data, storage_service)

    if input_format == "local_path":
        return _read_local_file(file_data)

    raise StorageServiceError(f"不支持的 input_format: {input_format}")


def _download_from_url(file_url: str) -> bytes:
    try:
        logger.info("从 URL 下载文件: %s...", file_url[:100])
        response = requests.get(file_url, timeout=120)
        response.raise_for_status()
        return response.content
    except requests.RequestException as e:
        raise StorageServiceError("从 URL 下载文件失败", str(e))


def _download_from_storage(object_key: str, storage_service: Dict[str, Any]) -> bytes:
    endpoint = str(storage_service.get("endpoint", "")).strip()
    access_key = str(storage_service.get("access_key", "")).strip()
    secret_key = str(storage_service.get("secret_key", "")).strip()
    bucket_name = str(storage_service.get("bucket_name", "")).strip()
    secure = bool(storage_service.get("secure", False))

    if not all((endpoint, access_key, secret_key, bucket_name)):
        raise StorageServiceError(
            "storage_service 缺少 endpoint/access_key/secret_key/bucket_name"
        )

    parsed = urlparse(endpoint)
    host = parsed.netloc if parsed.scheme in ("http", "https") else endpoint
    if not host:
        raise StorageServiceError("无法解析 storage_service.endpoint", endpoint)

    try:
        client = Minio(
            host, access_key=access_key, secret_key=secret_key, secure=secure
        )
        resp = client.get_object(bucket_name, object_key)
        try:
            data = resp.read()
        finally:
            resp.close()
            resp.release_conn()
        return data
    except S3Error as e:
        raise StorageServiceError(f"存储服务错误: {e.code}", e.message)
    except Exception as e:
        raise StorageServiceError("从对象存储下载文件失败", str(e))


def _read_local_file(file_path: str) -> bytes:
    try:
        logger.info("读取本地文件: %s", file_path)
        if not os.path.isfile(file_path):
            raise StorageServiceError(f"本地文件不存在: {file_path}")
        with open(file_path, "rb") as f:
            return f.read()
    except StorageServiceError:
        raise
    except Exception as e:
        raise StorageServiceError("读取本地文件失败", str(e))
