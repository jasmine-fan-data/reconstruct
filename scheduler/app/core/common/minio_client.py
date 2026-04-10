# -*- coding: utf-8 -*-

import re
import socket
import zipfile
import shutil
import asyncio
import threading
import traceback
from pathlib import Path
from urllib.parse import urlparse
from loguru import logger
from minio import Minio
from minio.error import S3Error
from concurrent.futures import ThreadPoolExecutor
import urllib3

from .config_manager import ConfigManager
from ..utils.obs_utils import parse_endpoint_url

# 下载时的读写缓冲区大小（1 MB），默认 16 KB 对大文件效率低
_DOWNLOAD_CHUNK_SIZE = 1024 * 1024


class MinioClient:
    """MinIO 客户端（异步，全局单例） """

    # ---------- 类级别共享资源（全局唯一） ----------

    _instance: "MinioClient" = None
    _instance_lock: threading.Lock = threading.Lock()

    _shared_client: Minio = None
    _shared_client_lock: threading.Lock = threading.Lock()

    # 线程池供全部调用方共享
    _executor = ThreadPoolExecutor(max_workers=20, thread_name_prefix="minio_worker")

    # ---------- 单例构造 ----------

    def __new__(cls):
        if cls._instance is None:
            with cls._instance_lock:
                if cls._instance is None:
                    instance = super().__new__(cls)
                    instance._initialized = False
                    cls._instance = instance
        return cls._instance

    def __init__(self):
        if self._initialized:
            return
        self._initialized = True
        self.config = ConfigManager()
        self.minio_config = self.config.minio_config

    # ---------- 客户端属性 ----------

    @property
    def client(self) -> Minio:
        """获取 Minio 客户端（类级缓存，全生命周期只初始化一次）"""
        if MinioClient._shared_client is None:
            with MinioClient._shared_client_lock:
                if MinioClient._shared_client is None:
                    self._init_shared_client()
        return MinioClient._shared_client

    def _init_shared_client(self):
        """初始化共享 Minio 客户端。"""
        endpoint = self.minio_config['endpoint']
        access_key = self.minio_config['access_key']
        secret_key = self.minio_config['secret_key']
        secure = self.minio_config.get('secure', False)

        logger.info("初始化存储客户端配置:")
        logger.info(f"  - endpoint: {endpoint}")
        logger.info(f"  - bucket:   {self.minio_config.get('bucket_name')}")
        logger.info(f"  - secure:   {secure}")

        clean_endpoint, clean_bucket = parse_endpoint_url(endpoint)

        if clean_bucket and clean_bucket != self.minio_config.get('bucket_name'):
            logger.info(f"从端点解析出存储桶名: {clean_bucket}")
            self.minio_config['bucket_name'] = clean_bucket

        logger.info(f"使用端点: {clean_endpoint}")

        try:
            # urllib3 连接池配置
            # - maxsize=20：每个 host 最多保持 20 条连接，与线程池 worker 数量匹配
            # - TCP_NODELAY：禁用 Nagle 算法，降低小包延迟
            # - SO_KEEPALIVE：保持长连接，减少重连开销
            http_client = urllib3.PoolManager(
                num_pools=5,
                maxsize=20,
                timeout=urllib3.Timeout(connect=10, read=120),
                retries=urllib3.Retry(
                    total=3,
                    backoff_factor=0.5,
                    status_forcelist=[500, 502, 503, 504],
                    raise_on_status=False,
                ),
                socket_options=[
                    (socket.IPPROTO_TCP, socket.TCP_NODELAY, 1),
                    (socket.SOL_SOCKET, socket.SO_KEEPALIVE, 1),
                ],
            )

            client = Minio(
                endpoint=clean_endpoint,
                access_key=access_key,
                secret_key=secret_key,
                secure=secure,
                http_client=http_client,
            )

            target_bucket = self.minio_config['bucket_name']
            logger.info(f"存储客户端初始化完成，目标存储桶: {target_bucket}")

            MinioClient._shared_client = client

        except Exception as e:
            logger.error(f"初始化存储客户端失败: {e}")
            raise

    def _parse_endpoint_for_s3(self, endpoint: str, default_bucket: str = None):
        """
        解析端点URL，使其兼容S3协议
        返回: (clean_endpoint, bucket_name)
        """
        original_endpoint = endpoint

        if not endpoint.startswith(('http://', 'https://')):
            endpoint = f'http://{endpoint}'

        try:
            parsed = urlparse(endpoint)
            clean_endpoint = parsed.netloc

            if parsed.port:
                clean_endpoint = f"{parsed.hostname}:{parsed.port}"
            else:
                clean_endpoint = parsed.hostname

            if parsed.scheme == 'https':
                self.minio_config['secure'] = True

            bucket_from_path = None
            if parsed.path and parsed.path != '/':
                path_parts = parsed.path.strip('/').split('/')
                if path_parts:
                    bucket_candidate = path_parts[0]
                    if re.match(r'^[a-z0-9][a-z0-9\.\-]{1,61}[a-z0-9]$', bucket_candidate):
                        bucket_from_path = bucket_candidate
                        logger.debug(f"从端点路径中发现存储桶名: {bucket_from_path}")

            final_bucket = bucket_from_path or default_bucket
            return clean_endpoint, final_bucket

        except Exception as e:
            logger.warning(f"解析端点URL失败 {original_endpoint}: {e}")
            return original_endpoint, default_bucket

    # ---------- 下载 ----------

    async def download_operator(self, zip_name: str, extract_dir: Path, temp_dir: Path,
                                published_path: str = None) -> bool:
        """异步下载并解压算子"""
        object_path = None
        bucket_name = self.minio_config['bucket_name']
        try:
            await self._async_create_dirs(temp_dir, extract_dir)

            local_zip_path = temp_dir / zip_name
            operators_path = self.minio_config.get('operators_path', 'operators')

            if published_path:
                if published_path.startswith(f"{bucket_name}/"):
                    object_path = published_path[len(bucket_name) + 1:]
                elif '/' in published_path:
                    object_path = published_path
                else:
                    object_path = f"{operators_path}/{published_path}"
            else:
                object_path = f"{operators_path}/{zip_name}"

            logger.info(f"异步下载算子: bucket={bucket_name}, object={object_path} -> {local_zip_path}")

            await self._async_fget_object(
                bucket_name=bucket_name,
                object_name=object_path,
                file_path=str(local_zip_path),
            )

            await self._async_unzip_without_top_level(local_zip_path, extract_dir)
            await self._async_cleanup_files(local_zip_path, temp_dir)

            logger.info(f"算子异步下载解压成功: {zip_name}")
            return True

        except S3Error as e:
            logger.error(f"存储下载失败: {e}")
            if hasattr(e, 'code'):
                logger.error(f"错误代码: {e.code}")
            if hasattr(e, 'message'):
                logger.error(f"错误消息: {e.message}")
            logger.error(
                f"详细信息 - bucket: {bucket_name}, object_path: {object_path}, published_path: {published_path}"
            )
            return False
        except Exception as e:
            logger.error(f"异步下载解压过程失败: {zip_name}, error: {e}")
            logger.error(f"详细堆栈: {traceback.format_exc()}")
            return False

    async def _async_create_dirs(self, *dirs):
        """异步创建目录"""
        loop = asyncio.get_event_loop()

        def _mk(dir_path: Path):
            dir_path.mkdir(parents=True, exist_ok=True)

        for dir_path in dirs:
            if not dir_path.exists():
                await loop.run_in_executor(self._executor, _mk, dir_path)

    async def _async_fget_object(self, bucket_name: str, object_name: str, file_path: str):
        """异步下载对象到本地文件（使用关键字参数，兼容当前 minio-py 版本）"""
        loop = asyncio.get_event_loop()
        client = self.client

        def download_sync():
            client.fget_object(
                bucket_name=bucket_name,
                object_name=object_name,
                file_path=file_path,
            )

        await loop.run_in_executor(self._executor, download_sync)

    async def _async_unzip_without_top_level(self, zip_path: Path, extract_dir: Path):
        """异步解压操作"""
        loop = asyncio.get_event_loop()
        await loop.run_in_executor(
            self._executor,
            self._sync_unzip_without_top_level,
            zip_path,
            extract_dir,
        )

    def _sync_unzip_without_top_level(self, zip_path: Path, extract_dir: Path):
        """同步解压（在线程池中执行）"""
        with zipfile.ZipFile(zip_path, 'r') as zip_ref:
            members = zip_ref.infolist()

            top_level_dirs = {
                m.filename.split('/')[0]
                for m in members
                if m.filename.count('/') > 0
            }

            strip_prefix = ""
            if len(top_level_dirs) == 1:
                strip_prefix = list(top_level_dirs)[0] + "/"

            for m in members:
                filename = m.filename

                if strip_prefix and filename.startswith(strip_prefix):
                    filename = filename[len(strip_prefix):]

                if not filename:
                    continue

                target_path = extract_dir / filename

                if m.is_dir():
                    target_path.mkdir(parents=True, exist_ok=True)
                else:
                    target_path.parent.mkdir(parents=True, exist_ok=True)
                    with zip_ref.open(m) as src, open(target_path, "wb") as dst:
                        shutil.copyfileobj(src, dst, length=_DOWNLOAD_CHUNK_SIZE)

    async def _async_cleanup_files(self, *paths):
        """异步清理文件或目录"""
        loop = asyncio.get_event_loop()

        def _unlink(path: Path):
            if path.exists() and path.is_file():
                path.unlink()

        def _rmtree(path: Path):
            if path.exists() and path.is_dir():
                shutil.rmtree(path, ignore_errors=True)

        for path in paths:
            if path.exists():
                fn = _unlink if path.is_file() else _rmtree
                await loop.run_in_executor(self._executor, fn, path)

    # ---------- 健康检查 ----------

    async def health_check(self) -> bool:
        """异步健康检查"""
        try:
            client = self.client
            bucket_name = self.minio_config.get('bucket_name')

            if not bucket_name:
                logger.error("配置中未找到存储桶名称")
                return False

            loop = asyncio.get_event_loop()

            def _check():
                buckets = client.list_buckets()
                names = [b.name for b in buckets]
                return bucket_name in names

            found = await loop.run_in_executor(self._executor, _check)
            if found:
                logger.info(f"存储桶 '{bucket_name}' 连接正常")
                return True
            else:
                logger.error(f"配置的存储桶 '{bucket_name}' 不存在")
                return False

        except Exception as e:
            logger.error(f"存储健康检查失败: {e}")
            return False

    # ---------- 工具方法 ----------

    def get_client_info(self) -> dict:
        """获取客户端信息，用于调试"""
        ak = self.minio_config.get('access_key') or ''
        return {
            "endpoint": self.minio_config.get('endpoint'),
            "bucket_name": self.minio_config.get('bucket_name'),
            "access_key": ak[:5] + "..." if ak else None,
            "secure": self.minio_config.get('secure'),
            "operators_path": self.minio_config.get('operators_path'),
        }