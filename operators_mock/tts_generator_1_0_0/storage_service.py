# -*- coding: utf-8 -*-
"""
对象存储服务模块

负责将音频上传至对象存储服务（兼容 S3 协议，如 MinIO、阿里云 OSS 等）。
"""

import os
import uuid
import tempfile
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


def generate_object_key(audio_path: str = "", audio_format: str = "mp3") -> str:
    """
    生成唯一的对象存储路径

    Args:
        audio_path: 音频存储路径前缀
        audio_format: 音频格式（mp3/wav）

    Returns:
        str: 唯一的对象键名
    """
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    unique_id = uuid.uuid4().hex[:8]
    filename = f"audio_{timestamp}_{unique_id}.{audio_format}"

    # 确保路径格式正确
    if audio_path:
        path = audio_path.strip("/")
        return f"{path}/{filename}"
    return filename


def upload_audio_from_bytes(
    storage_service: Dict[str, Any],
    audio_data: bytes,
    audio_format: str = "mp3"
) -> str:
    """
    上传音频二进制数据到对象存储

    Args:
        storage_service: 存储服务配置
        audio_data: 音频二进制数据
        audio_format: 音频格式（mp3/wav）

    Returns:
        str: 音频文件的访问 URL

    Raises:
        StorageServiceError: 上传失败
    """
    endpoint = storage_service.get("endpoint", "").strip()
    access_key = storage_service.get("access_key", "").strip()
    secret_key = storage_service.get("secret_key", "").strip()
    bucket_name = storage_service.get("bucket_name", "").strip()
    audio_path = storage_service.get("audio_path", "")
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
    object_key = generate_object_key(audio_path, audio_format)

    # 确定 Content-Type
    content_type_map = {
        "mp3": "audio/mpeg",
        "wav": "audio/wav",
        "m4a": "audio/mp4",
        "aac": "audio/aac"
    }
    content_type = content_type_map.get(audio_format.lower(), "audio/mpeg")

    if HAS_MINIO:
        return _upload_with_minio(
            endpoint=endpoint,
            access_key=access_key,
            secret_key=secret_key,
            bucket_name=bucket_name,
            object_key=object_key,
            audio_data=audio_data,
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
    audio_data: bytes,
    content_type: str,
    secure: bool = True
) -> str:
    """
    使用 MinIO SDK 上传音频到 S3 兼容存储

    Args:
        endpoint: 存储服务地址（不包含 http:// 或 https://）
        access_key: 访问密钥
        secret_key: 密钥
        bucket_name: 存储桶名称
        object_key: 对象键
        audio_data: 音频字节数据
        content_type: Content-Type
        secure: 是否使用 HTTPS

    Returns:
        str: 音频访问 URL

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

        logger.info(f"上传音频到对象存储: bucket={bucket_name}, key={object_key}")

        # 上传文件（假设存储桶已存在）
        from io import BytesIO
        data = BytesIO(audio_data)

        minio_client.put_object(
            bucket_name=bucket_name,
            object_name=object_key,
            data=data,
            length=len(audio_data),
            content_type=content_type
        )

        # 构建访问 URL
        scheme = "https" if secure else "http"
        audio_url = f"{scheme}://{endpoint_host}/{bucket_name}/{object_key}"

        logger.info(f"音频上传成功: {audio_url}")
        return audio_url

    except S3Error as e:
        raise StorageServiceError(
            f"存储服务错误: {e.code}",
            e.message
        )
    except Exception as e:
        raise StorageServiceError("上传音频到对象存储失败", str(e))


def save_audio_to_file(
    audio_data: bytes,
    audio_format: str = "mp3",
    output_dir: str = None
) -> str:
    """
    保存音频到本地文件

    Args:
        audio_data: 音频二进制数据
        audio_format: 音频格式（mp3/wav）
        output_dir: 输出目录（默认为系统临时目录）

    Returns:
        str: 本地文件路径

    Raises:
        StorageServiceError: 保存失败
    """
    try:
        # 创建输出目录
        if output_dir is None:
            output_dir = tempfile.gettempdir()

        tts_output_dir = os.path.join(output_dir, "tts_output")
        os.makedirs(tts_output_dir, exist_ok=True)

        # 生成文件名
        timestamp = datetime.utcnow().strftime("%Y%m%d_%H%M%S")
        unique_id = uuid.uuid4().hex[:8]
        filename = f"audio_{timestamp}_{unique_id}.{audio_format}"
        file_path = os.path.join(tts_output_dir, filename)

        # 写入文件
        with open(file_path, 'wb') as f:
            f.write(audio_data)

        logger.info(f"音频已保存到本地文件: {file_path}")
        return file_path

    except Exception as e:
        error_msg = f"保存本地文件失败: {e}"
        logger.error(error_msg)
        raise StorageServiceError(error_msg, str(e))


def save_audio_to_file(
    audio_data: bytes,
    audio_format: str = "mp3",
    output_dir: str = None
) -> str:
    """
    保存音频到本地文件

    Args:
        audio_data: 音频二进制数据
        audio_format: 音频格式（mp3/wav）
        output_dir: 输出目录（默认为系统临时目录）

    Returns:
        str: 本地文件路径

    Raises:
        StorageServiceError: 保存失败
    """
    try:
        # 创建输出目录
        if output_dir is None:
            output_dir = tempfile.gettempdir()

        tts_output_dir = os.path.join(output_dir, "tts_output")
        os.makedirs(tts_output_dir, exist_ok=True)

        # 生成文件名
        timestamp = datetime.utcnow().strftime("%Y%m%d_%H%M%S")
        filename = f"audio_{timestamp}.{audio_format}"
        file_path = os.path.join(tts_output_dir, filename)

        # 写入文件
        with open(file_path, 'wb') as f:
            f.write(audio_data)

        logger.info(f"音频已保存到本地文件: {file_path}")
        return file_path

    except Exception as e:
        error_msg = f"保存本地文件失败: {e}"
        logger.error(error_msg)
        raise StorageServiceError(error_msg, str(e))
