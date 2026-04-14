# -*- coding: utf-8 -*-
"""对象存储与文件输入：Base64、URL、MinIO 存储、本地文件路径下载。"""

import base64
import ipaddress
import os
import socket
from pathlib import Path
from typing import Any, Dict, Optional
from urllib.parse import urljoin, urlparse

import requests
from minio import Minio
from minio.error import S3Error

from log import logger

_WORKSPACE_ROOT = Path(__file__).resolve().parents[2]
_ALLOWED_URL_SCHEMES = {"http", "https"}
_DENYLIST_HOSTS = {"localhost"}
_ALLOWED_URL_PORTS = {None, 80, 443}
_MAX_REDIRECTS = 3


class StorageServiceError(Exception):
    """对象存储或输入解析异常。"""

    def __init__(self, message: str, detail: Optional[str] = None, code: int = 500):
        super().__init__(message)
        self.message = message
        self.detail = detail or message
        self.code = code


def validate_public_url(file_url: str) -> str:
    """校验 URL 仅允许访问公网 HTTP(S) 地址。"""
    normalized_url = str(file_url or "").strip()
    parsed = urlparse(normalized_url)

    if parsed.scheme not in _ALLOWED_URL_SCHEMES:
        raise StorageServiceError("url 仅支持 http/https 协议", code=400)
    if not parsed.hostname:
        raise StorageServiceError("url 缺少主机名", code=400)
    if parsed.username or parsed.password:
        raise StorageServiceError("url 不允许包含用户名或密码", code=400)
    if parsed.port not in _ALLOWED_URL_PORTS:
        raise StorageServiceError("url 端口不在允许范围内", str(parsed.port), code=400)

    host = parsed.hostname.lower()
    if host in _DENYLIST_HOSTS:
        raise StorageServiceError("url 指向受限地址，不允许访问", host, code=400)

    _ensure_public_host(host)
    return normalized_url


def validate_local_path(file_path: str) -> str:
    """校验本地路径必须位于当前工作区内。"""
    raw_path = str(file_path or "").strip()
    candidate = Path(raw_path)
    if not candidate.is_absolute():
        candidate = _WORKSPACE_ROOT / candidate

    try:
        resolved = candidate.resolve(strict=False)
        resolved.relative_to(_WORKSPACE_ROOT)
    except ValueError as exc:
        raise StorageServiceError("local_path 超出工作区范围，不允许访问", raw_path, code=400) from exc

    if resolved.exists():
        try:
            resolved = candidate.resolve(strict=True)
            resolved.relative_to(_WORKSPACE_ROOT)
        except FileNotFoundError:
            pass
        except ValueError as exc:
            raise StorageServiceError("local_path 超出工作区范围，不允许访问", raw_path, code=400) from exc

        if resolved.is_dir():
            raise StorageServiceError("local_path 必须指向文件", str(resolved), code=400)

    return str(resolved)


def download_file(
    file_data: str,
    input_format: str,
    storage_service: Optional[Dict[str, Any]] = None,
) -> bytes:
    """根据 input_format 获取文件字节内容。"""
    if input_format == "base64":
        try:
            normalized_file_data = "".join(str(file_data).split())
            return base64.b64decode(normalized_file_data, validate=True)
        except Exception as e:
            raise StorageServiceError("Base64 解码失败", str(e), code=400)

    if input_format == "url":
        return _download_from_url(validate_public_url(file_data))

    if input_format == "storage":
        if not storage_service:
            raise StorageServiceError("input_format=storage 时必须提供 storage_service", code=400)
        return _download_from_storage(file_data, storage_service)

    if input_format == "local_path":
        return _read_local_file(validate_local_path(file_data))

    raise StorageServiceError(f"不支持的 input_format: {input_format}", code=400)


def _download_from_url(file_url: str) -> bytes:
    try:
        current_url = file_url
        for _ in range(_MAX_REDIRECTS + 1):
            logger.info("从 URL 下载文件: %s...", current_url[:100])
            response = requests.get(current_url, timeout=120, allow_redirects=False)

            if response.is_redirect or response.is_permanent_redirect:
                location = response.headers.get("Location")
                if not location:
                    raise StorageServiceError("url 重定向缺少 Location 头", code=500)
                current_url = validate_public_url(urljoin(current_url, location))
                continue

            response.raise_for_status()
            return response.content

        raise StorageServiceError("url 重定向次数超过限制")
    except requests.RequestException as e:
        raise StorageServiceError("从 URL 下载文件失败", str(e))


def _download_from_storage(object_key: str, storage_service: Dict[str, Any]) -> bytes:
    endpoint = str(storage_service.get("endpoint", "")).strip()
    access_key = str(storage_service.get("access_key", "")).strip()
    secret_key = str(storage_service.get("secret_key", "")).strip()
    bucket_name = str(storage_service.get("bucket_name", "")).strip()
    secure = bool(storage_service.get("secure", False))

    if not all((endpoint, access_key, secret_key, bucket_name)):
        raise StorageServiceError("storage_service 缺少 endpoint/access_key/secret_key/bucket_name", code=400)

    parsed = urlparse(endpoint)
    host = parsed.netloc if parsed.scheme in ("http", "https") else endpoint
    if not host:
        raise StorageServiceError("无法解析 storage_service.endpoint", endpoint, code=400)

    try:
        client = Minio(host, access_key=access_key, secret_key=secret_key, secure=secure)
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
            raise StorageServiceError(f"本地文件不存在: {file_path}", code=400)
        with open(file_path, "rb") as f:
            return f.read()
    except StorageServiceError:
        raise
    except Exception as e:
        raise StorageServiceError("读取本地文件失败", str(e))


def _ensure_public_host(host: str) -> None:
    for address in _resolve_host_addresses(host):
        if _is_forbidden_ip(address):
            raise StorageServiceError("url 指向受限地址，不允许访问", str(address), code=400)


def _resolve_host_addresses(host: str) -> list[ipaddress._BaseAddress]:
    try:
        return [ipaddress.ip_address(host)]
    except ValueError:
        pass

    try:
        infos = socket.getaddrinfo(host, None)
    except socket.gaierror as exc:
        raise StorageServiceError("url 主机解析失败", str(exc), code=400) from exc

    addresses: list[ipaddress._BaseAddress] = []
    for info in infos:
        sockaddr = info[4]
        if not sockaddr:
            continue
        try:
            addresses.append(ipaddress.ip_address(sockaddr[0]))
        except ValueError:
            continue

    if not addresses:
        raise StorageServiceError("url 主机解析失败", host, code=400)
    return addresses


def _is_forbidden_ip(address: ipaddress._BaseAddress) -> bool:
    return any(
        (
            address.is_private,
            address.is_loopback,
            address.is_link_local,
            address.is_multicast,
            address.is_reserved,
            address.is_unspecified,
        )
    )
