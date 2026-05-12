"""MinIO 存储适配层。

这里继续保留 `obs://bucket/key` 这种 URI 形式，
这样上层重构逻辑和任务协议都不用跟着改。
底层实现改为 MinIO Python SDK，适配当前对象存储环境。
"""

import os
from pathlib import Path
from typing import Dict, List, Optional, Tuple
from urllib.parse import urlparse

from log import init_logger

logger = init_logger(name="obs_storage", log_dir="logs")


def parse_obs_uri(obs_uri: str) -> Tuple[str, str]:
    """把 `obs://bucket/key` 解析成 bucket 和 object key。"""
    parsed = urlparse(obs_uri)
    if parsed.scheme != "obs" or not parsed.netloc or not parsed.path:
        raise RuntimeError(f"invalid obs uri: {obs_uri}")
    return parsed.netloc, parsed.path.lstrip("/")


def normalize_obs_key(*parts: str) -> str:
    """把多段路径拼成标准对象 key。"""
    normalized = [str(part).strip().strip("/") for part in parts if str(part).strip().strip("/")]
    return "/".join(normalized)


def build_obs_uri(bucket: str, key: str) -> str:
    """根据 bucket 和对象 key 拼出 `obs://bucket/key`。"""
    normalized_bucket = str(bucket).strip()
    normalized_key = normalize_obs_key(key)
    if not normalized_bucket:
        raise RuntimeError("missing required config: obs.bucket")
    if not normalized_key:
        raise RuntimeError("obs key cannot be empty")
    return f"obs://{normalized_bucket}/{normalized_key}"


class ObsStorageClient:
    """对象存储客户端封装。

    虽然类名仍叫 `ObsStorageClient`，但当前底层实现已经切到 MinIO。
    这样上层调用接口不变，便于平滑替换。
    """

    def __init__(self, config: Dict):
        self.config = config or {}
        self._client = self._build_client()

    @staticmethod
    def _ensure_parent_dir(local_path: str) -> None:
        Path(local_path).parent.mkdir(parents=True, exist_ok=True)

    @staticmethod
    def _parse_endpoint(endpoint: str) -> Tuple[str, bool]:
        """把 endpoint 解析成 MinIO SDK 需要的 endpoint + secure。"""
        raw = str(endpoint or "").strip()
        if not raw:
            raise RuntimeError("missing required config: obs.endpoint")

        if "://" not in raw:
            raw = f"http://{raw}"
        parsed = urlparse(raw)
        host = parsed.netloc or parsed.path
        if not host:
            raise RuntimeError(f"invalid obs.endpoint: {endpoint}")
        secure = parsed.scheme.lower() == "https"
        return host, secure

    def _build_client(self):
        try:
            from minio import Minio  # type: ignore
        except ImportError as exc:
            raise RuntimeError(
                "MinIO SDK not installed. Please install the Python package `minio`."
            ) from exc

        endpoint = self.config.get("endpoint")
        access_key = self.config.get("access_key")
        secret_key = self.config.get("secret_key")
        session_token = self.config.get("session_token")
        region = self.config.get("region") or None
        cert_check = bool(self.config.get("ssl_verify", False))

        if not access_key:
            raise RuntimeError("missing required config: obs.access_key")
        if not secret_key:
            raise RuntimeError("missing required config: obs.secret_key")

        server, secure = self._parse_endpoint(str(endpoint))
        return Minio(
            endpoint=server,
            access_key=str(access_key),
            secret_key=str(secret_key),
            session_token=str(session_token) if session_token else None,
            secure=secure,
            region=str(region) if region else None,
            cert_check=cert_check,
        )

    def download_file(self, obs_uri: str, local_path: str) -> str:
        """从对象存储下载文件到本地。"""
        bucket, key = parse_obs_uri(obs_uri)
        self._ensure_parent_dir(local_path)
        logger.info("storage download start: uri=%s local=%s", obs_uri, local_path)
        self._client.fget_object(
            bucket_name=bucket,
            object_name=key,
            file_path=local_path,
        )
        logger.info("storage download finished: uri=%s local=%s", obs_uri, local_path)
        return local_path

    def read_text(self, obs_uri: str, encoding: str = "utf-8") -> str:
        """读取对象存储里的文本对象。"""
        bucket, key = parse_obs_uri(obs_uri)
        logger.info("storage read text start: uri=%s", obs_uri)
        response = self._client.get_object(
            bucket_name=bucket,
            object_name=key,
        )
        try:
            return response.read().decode(encoding)
        finally:
            response.close()
            response.release_conn()

    def upload_file(self, local_path: str, obs_uri: str) -> None:
        """上传本地文件到对象存储。"""
        bucket, key = parse_obs_uri(obs_uri)
        logger.info("storage upload start: local=%s uri=%s", local_path, obs_uri)
        self._client.fput_object(
            bucket_name=bucket,
            object_name=key,
            file_path=local_path,
        )
        logger.info("storage upload finished: local=%s uri=%s", local_path, obs_uri)

    def list_objects(
        self,
        bucket: str,
        prefix: str = "",
        max_items: Optional[int] = None,
    ) -> List[Dict[str, object]]:
        """列出 bucket 下某个前缀的对象。"""
        normalized_bucket = str(bucket or "").strip()
        if not normalized_bucket:
            raise RuntimeError("bucket cannot be empty")

        normalized_prefix = str(prefix or "").strip().strip("/")
        if normalized_prefix:
            normalized_prefix = f"{normalized_prefix}/" if not normalized_prefix.endswith("/") else normalized_prefix

        collected: List[Dict[str, object]] = []
        iterator = self._client.list_objects(
            bucket_name=normalized_bucket,
            prefix=normalized_prefix or None,
            recursive=True,
        )
        for item in iterator:
            key = getattr(item, "object_name", "")
            if not key:
                continue
            collected.append(
                {
                    "key": key,
                    "size": getattr(item, "size", None),
                    "last_modified": getattr(item, "last_modified", None),
                    "etag": getattr(item, "etag", None),
                }
            )
            if max_items is not None and len(collected) >= max_items:
                break
        return collected
