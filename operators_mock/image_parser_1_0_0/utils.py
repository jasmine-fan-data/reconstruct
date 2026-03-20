# -*- coding: utf-8 -*-
import base64
import os
import mimetypes
from urllib.parse import urlparse
from datetime import timedelta
from typing import Dict, Optional
from PIL import Image
from minio import Minio
from minio.error import S3Error
import requests
from log import logger


def convert_image_to_32bit(image_path: str, output_path: str = "./temp_32bit_img.png") -> bool:
    """
    将24位RGB图片转换为32位RGBA图片（解决LLM解析空返回）
    :param image_path: 原始24位图片路径
    :param output_path: 转换后的32位图片路径
    :return: 是否转换成功
    """
    try:
        # 打开图片并转换为RGBA（32位）
        with Image.open(image_path) as img:
            if img.mode != "RGBA":
                # 转换为RGBA（添加透明通道）
                rgba_img = img.convert("RGBA")
                rgba_img.save(output_path, format="PNG")
                logger.info(f"✅ 图片已从{img.mode}转为RGBA（32位）→ {output_path}")
            else:
                # 已是32位，直接复制
                img.save(output_path, format="PNG")
                logger.info("✅ 图片已是32位RGBA，无需转换")
        return True
    except Exception as e:
        logger.error(f"❌ 图片位数转换失败 → {str(e)}")
        return False


def download_from_storage(storage_config: Dict, local_save_path: str) -> bool:
    """
    直接从对象存储下载文件到本地（绕过URL访问问题）
    :param storage_config: 对象存储配置
    :param local_save_path: 本地保存路径（如 ./downloaded_img.png）
    :return: 是否下载成功
    """
    try:
        # 解析配置
        parsed_endpoint = urlparse(storage_config["endpoint"])
        endpoint_host = parsed_endpoint.netloc or parsed_endpoint.path
        client = Minio(
            endpoint_host,
            access_key=storage_config["access_key"],
            secret_key=storage_config["secret_key"],
            secure=storage_config["secure"],
            cert_check=False
        )

        # 下载文件到本地
        client.fget_object(
            bucket_name=storage_config["bucket_name"],
            object_name=storage_config["image_path"],
            file_path=local_save_path
        )
        logger.info(f"✅ 文件已下载到本地 → {local_save_path}")
        return True

    except Exception as e:
        logger.error(f"❌ 文件下载失败 → {str(e)}")
        return False


def download_from_url(url: str, local_save_path: str = "./temp_url_img.png") -> bool:
    """
    从URL下载图片到本地
    :param url: 图片URL
    :param local_save_path: 本地保存路径
    :return: 是否下载成功
    """
    try:
        resp = requests.get(url, timeout=30, stream=True)
        resp.raise_for_status()
        with open(local_save_path, "wb") as f:
            for chunk in resp.iter_content(chunk_size=8192):
                f.write(chunk)
        logger.info(f"✅ URL图片已下载到本地 → {local_save_path}")
        return True
    except Exception as e:
        logger.error(f"❌ URL图片下载失败 → {str(e)}")
        return False


def file_to_base64(file_path: str, with_prefix: bool = True, max_size: int = 10 * 1024 * 1024) -> Optional[str]:
    """优化版Base64转换（不变）"""
    file_size = os.path.getsize(file_path)
    if file_size > max_size:
        logger.error(f"❌ 文件过大（{file_size / 1024 / 1024:.1f}MB），超过10MB上限")
        return None
    if not os.path.exists(file_path) or not os.path.isfile(file_path):
        logger.error(f"❌ 文件不存在 → {file_path}")
        return None

    try:
        mime_map = {
            ".png": "image/png",
            ".jpg": "image/jpeg",
            ".jpeg": "image/jpeg",
            ".webp": "image/webp",
            ".gif": "image/gif"
        }
        ext = os.path.splitext(file_path)[-1].lower()
        mime_type = mime_map.get(ext, mimetypes.guess_type(file_path)[0] or "image/png")

        with open(file_path, "rb") as f:
            file_bytes = f.read()

        base64_str = base64.b64encode(file_bytes).decode("utf-8")
        logger.info(f"✅ Base64转换完成：长度={len(base64_str)}，类型={mime_type}")

        if with_prefix:
            base64_str = f"data:{mime_type};base64,{base64_str}"

        return base64_str
    except Exception as e:
        logger.error(f"❌ Base64转换失败 → {str(e)}")
        return None


def get_image_access_url(storage_config: Dict) -> Optional[str]:
    """
    从对象存储配置生成【可直接下载】的预签名URL
    :param storage_config: 对象存储配置
    :return: 可下载的URL（失败返回None）
    """
    try:
        # 解析配置
        parsed_endpoint = urlparse(storage_config["endpoint"])
        endpoint_host = parsed_endpoint.netloc or parsed_endpoint.path
        access_key = storage_config["access_key"]
        secret_key = storage_config["secret_key"]
        bucket_name = storage_config["bucket_name"]
        object_key = storage_config["image_path"]
        secure = storage_config["secure"]

        # 创建MinIO客户端
        client = Minio(
            endpoint_host,
            access_key=access_key,
            secret_key=secret_key,
            secure=secure,
            cert_check=False  # 内网环境关闭证书检查
        )

        # 核心修复：添加下载头参数
        # 提取文件名（如 img_20260318_103122_abea635d.png）
        file_name = object_key.split("/")[-1]
        # 构造强制下载的响应头参数
        extra_params = {
            "response-content-disposition": f"attachment; filename={file_name}",
            "response-content-type": "application/octet-stream"  # 强制二进制流（触发下载）
        }

        # 生成预签名URL（有效期24小时，带下载参数）
        expires = timedelta(seconds=86400)
        presigned_url = client.presigned_get_object(
            bucket_name=bucket_name,
            object_name=object_key,
            expires=expires,
            extra_query_params=extra_params  # 关键：添加下载参数
        )

        logger.info(f"✅ 对象存储下载URL生成成功 → {presigned_url}")
        return presigned_url

    except S3Error as e:
        logger.error(f"❌ 对象存储URL生成失败 → {e.code} - {e.message}")
        return None
    except Exception as e:
        logger.error(f"❌ 对象存储URL生成异常 → {str(e)}")
        return None


def normalize_image_input(
        image_data: str,
        input_format: str,
        storage_service: Optional[Dict] = None
) -> Optional[str]:
    """
    归一化输入：所有格式统一转为Base64
    """
    if input_format == "storage":
        if not storage_service:
            logger.error("❌ storage_service不能为空")
            return None

        # 1. 下载24位图片到本地
        local_24bit_path = "./temp_24bit_img.png"
        if not download_from_storage(storage_service, local_24bit_path):
            return None

        # 2. 转换为32位RGBA图片
        local_32bit_path = "./temp_32bit_img.png"
        if not convert_image_to_32bit(local_24bit_path, local_32bit_path):
            return None

        # 3. 转换32位图片为Base64
        base64_str = file_to_base64(local_32bit_path, with_prefix=True, max_size=10 * 1024 * 1024)

        # 4. 清理临时文件（可选）
        os.remove(local_24bit_path)
        os.remove(local_32bit_path)

        return base64_str

    elif input_format == "base64":
        if not image_data.startswith("data:"):
            logger.info("⚠️ 补全Base64前缀")
            image_data = f"data:image/png;base64,{image_data}"
        try:
            prefix, b64 = image_data.split(",", 1)
            base64.b64decode(b64, validate=True)
        except:
            logger.error("❌ Base64格式无效")
            return None
        return image_data

    elif input_format == "url":
        # 1. 从URL下载图片到本地
        local_url_img_path = "./temp_url_img.png"
        if not download_from_url(image_data, local_url_img_path):
            return None

        # 2. 转换为32位RGBA图片（保持和storage格式一致的处理逻辑）
        local_32bit_path = "./temp_url_32bit_img.png"
        if not convert_image_to_32bit(local_url_img_path, local_32bit_path):
            return None

        # 3. 转换为Base64
        base64_str = file_to_base64(local_32bit_path, with_prefix=True, max_size=10 * 1024 * 1024)

        # 4. 清理临时文件（可选）
        os.remove(local_url_img_path)
        os.remove(local_32bit_path)

        return base64_str

    else:
        logger.error(f"❌ 不支持的格式 → {input_format}")
        return None