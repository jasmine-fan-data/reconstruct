# -*- coding: utf-8 -*-
import base64
import os
import mimetypes
from urllib.parse import urlparse
from datetime import timedelta
from typing import Dict, Optional
from minio import Minio
from minio.error import S3Error

# 在 utils.py 中新增函数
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
        print(f"✅ 文件已下载到本地 → {local_save_path}")
        return True

    except Exception as e:
        print(f"❌ 文件下载失败 → {str(e)}")
        return False


def file_to_base64(file_path: str, with_prefix: bool = False) -> Optional[str]:
    """
    读取本地图片/PDF并转换为base64编码字符串
    :param file_path: 本地文件路径
    :param with_prefix: 是否带 data:{mime_type};base64, 前缀
    :return: base64字符串（失败返回None）
    """
    if not os.path.exists(file_path) or not os.path.isfile(file_path):
        print(f"❌ 错误：文件路径无效或不存在 → {file_path}")
        return None

    try:
        # 动态获取文件MIME类型
        mime_type, _ = mimetypes.guess_type(file_path)
        mime_type = mime_type or "application/octet-stream"

        with open(file_path, "rb") as f:
            file_bytes = f.read()

        base64_str = base64.b64encode(file_bytes).decode("utf-8")

        if with_prefix:
            base64_str = f"data:{mime_type};base64,{base64_str}"

        print(f"✅ 文件转换成功！类型：{mime_type}，base64长度：{len(base64_str)} 字符")
        return base64_str

    except Exception as e:
        print(f"❌ 文件转换失败 → {str(e)}")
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

        print(f"✅ 对象存储下载URL生成成功 → {presigned_url}")
        return presigned_url

    except S3Error as e:
        print(f"❌ 对象存储URL生成失败 → {e.code} - {e.message}")
        return None
    except Exception as e:
        print(f"❌ 对象存储URL生成异常 → {str(e)}")
        return None


def normalize_image_input(
        image_data: str,
        input_format: str,
        storage_service: Optional[Dict] = None
) -> Optional[str]:
    """
    图像输入归一化：storage模式改为先下载到本地，再转Base64
    """
    # 1. 对象存储 → 下载到本地 → 转Base64（绕过URL访问问题）
    if input_format == "storage":
        if not storage_service:
            print("❌ storage_service不能为空")
            return None
        # 本地临时保存路径
        local_path = "./temp_storage_img.png"
        # 下载文件
        if not download_from_storage(storage_service, local_path):
            return None
        # 转换为Base64（带前缀）
        return file_to_base64(local_path, with_prefix=True)

    # 2. Base64/URL 逻辑保持不变
    elif input_format == "base64":
        if not image_data.startswith("data:"):
            image_data = f"data:image/png;base64,{image_data}"
        return image_data
    elif input_format == "url":
        if not image_data.startswith(("http://", "https://")):
            print("❌ URL格式无效")
            return None
        return image_data
    else:
        print(f"❌ 不支持的格式 → {input_format}")
        return None