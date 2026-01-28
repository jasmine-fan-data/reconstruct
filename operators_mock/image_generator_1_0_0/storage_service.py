# -*- coding: utf-8 -*-
"""
对象存储服务模块

负责将图像上传至对象存储服务（兼容 S3 协议，如 MinIO、阿里云 OSS 等），
支持从 base64 数据或 URL 下载后上传。
"""

import base64
import uuid
import requests
from datetime import datetime
from typing import Dict, Any, Optional
from urllib.parse import urlparse

from log import logger

# 尝试导入 minio，如果未安装则提供降级方案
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


def generate_object_key(image_path: str = "", image_format: str = "png") -> str:
    """
    生成唯一的对象存储路径

    Args:
        image_path: 图像存储路径前缀
        image_format: 图像格式（png/jpg/webp）

    Returns:
        str: 唯一的对象键名
    """
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    unique_id = uuid.uuid4().hex[:8]
    filename = f"img_{timestamp}_{unique_id}.{image_format}"

    # 确保路径格式正确
    if image_path:
        path = image_path.strip("/")
        return f"{path}/{filename}"
    return filename


def upload_image_from_base64(
    storage_service: Dict[str, Any],
    base64_data: str,
    image_format: str = "png"
) -> str:
    """
    将 base64 编码的图像上传到对象存储

    Args:
        storage_service: 存储服务配置
        base64_data: Base64 编码的图像数据
        image_format: 图像格式

    Returns:
        str: 上传后的图像访问 URL

    Raises:
        StorageServiceError: 上传失败
    """
    # 解码 base64 数据
    try:
        image_bytes = base64.b64decode(base64_data)
    except Exception as e:
        raise StorageServiceError("Base64 数据解码失败", str(e))

    return _upload_bytes(storage_service, image_bytes, image_format)


def upload_image_from_url(
    storage_service: Dict[str, Any],
    image_url: str,
    image_format: str = "png"
) -> str:
    """
    从 URL 下载图像并上传到对象存储

    Args:
        storage_service: 存储服务配置
        image_url: 图像 URL
        image_format: 图像格式

    Returns:
        str: 上传后的图像访问 URL

    Raises:
        StorageServiceError: 下载或上传失败
    """
    # 下载图像
    try:
        logger.info(f"从 URL 下载图像: {image_url[:100]}...")
        response = requests.get(image_url, timeout=60)
        if response.status_code != 200:
            raise StorageServiceError(
                "下载图像失败",
                f"HTTP {response.status_code}"
            )
        image_bytes = response.content
    except requests.exceptions.RequestException as e:
        raise StorageServiceError("下载图像失败", str(e))

    return _upload_bytes(storage_service, image_bytes, image_format)


def _upload_bytes(
    storage_service: Dict[str, Any],
    image_bytes: bytes,
    image_format: str = "png"
) -> str:
    """
    将图像字节数据上传到对象存储

    Args:
        storage_service: 存储服务配置
        image_bytes: 图像字节数据
        image_format: 图像格式

    Returns:
        str: 上传后的图像访问 URL

    Raises:
        StorageServiceError: 上传失败
    """
    endpoint = storage_service.get("endpoint", "").strip()
    access_key = storage_service.get("access_key", "").strip()
    secret_key = storage_service.get("secret_key", "").strip()
    bucket_name = storage_service.get("bucket_name", "").strip()
    image_path = storage_service.get("images_path", "")
    secure = storage_service.get("secure", True)

    # 参数校验
    if not endpoint:
        raise StorageServiceError(
            "存储服务配置缺少 endpoint",
            "请在 storage_service.endpoint 中配置对象存储服务地址，如：minio.example.com:9000"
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

    # 生成对象键
    object_key = generate_object_key(image_path, image_format)

    # 确定 Content-Type
    content_type_map = {
        "png": "image/png",
        "jpg": "image/jpeg",
        "jpeg": "image/jpeg",
        "webp": "image/webp",
        "gif": "image/gif"
    }
    content_type = content_type_map.get(image_format.lower(), "image/png")

    if HAS_MINIO:
        return _upload_with_minio(
            endpoint=endpoint,
            access_key=access_key,
            secret_key=secret_key,
            bucket_name=bucket_name,
            object_key=object_key,
            image_bytes=image_bytes,
            content_type=content_type,
            secure=secure
        )
    else:
        # 降级方案：使用预签名 URL 或直接返回错误
        raise StorageServiceError(
            "minio 未安装",
            "请安装 minio 库以启用对象存储功能: pip install minio"
        )


def _upload_with_minio(
    endpoint: str,
    access_key: str,
    secret_key: str,
    bucket_name: str,
    object_key: str,
    image_bytes: bytes,
    content_type: str,
    secure: bool = True
) -> str:
    """
    使用 MinIO SDK 上传图像到 S3 兼容存储

    Args:
        endpoint: 存储服务地址（不包含 http:// 或 https://）
        access_key: 访问密钥
        secret_key: 密钥
        bucket_name: 存储桶名称
        object_key: 对象键
        image_bytes: 图像字节数据
        content_type: Content-Type
        secure: 是否使用 HTTPS

    Returns:
        str: 图像访问 URL

    Raises:
        StorageServiceError: 上传失败
    """
    try:
        # 解析 endpoint，移除协议前缀（MinIO SDK 不需要协议）
        parsed = urlparse(endpoint)
        if parsed.scheme in ("http", "https"):
            # 有效的协议前缀，使用 netloc
            endpoint_host = parsed.netloc
        else:
            # 无协议前缀或非标准协议，直接使用原值
            endpoint_host = endpoint
        
        # 验证 endpoint_host 不为空
        if not endpoint_host or endpoint_host.strip() == "":
            raise StorageServiceError(
                "存储服务 endpoint 解析失败",
                f"无法从 '{endpoint}' 中解析出有效的主机地址"
            )
        
        logger.debug(f"MinIO endpoint 解析: 原始='{endpoint}', 解析后='{endpoint_host}', secure={secure}")

        # 创建 MinIO 客户端
        minio_client = Minio(
            endpoint=endpoint_host,
            access_key=access_key,
            secret_key=secret_key,
            secure=secure
        )

        logger.info(f"上传图像到对象存储: bucket={bucket_name}, key={object_key}")

        # 上传文件（假设存储桶已存在）
        from io import BytesIO
        data = BytesIO(image_bytes)
        
        minio_client.put_object(
            bucket_name=bucket_name,
            object_name=object_key,
            data=data,
            length=len(image_bytes),
            content_type=content_type
        )

        # 构建访问 URL
        scheme = "https" if secure else "http"
        image_url = f"{scheme}://{endpoint_host}/{bucket_name}/{object_key}"

        logger.info(f"图像上传成功: {image_url}")
        return image_url

    except S3Error as e:
        raise StorageServiceError(
            f"存储服务错误: {e.code}",
            e.message
        )
    except Exception as e:
        raise StorageServiceError("上传图像到对象存储失败", str(e))
