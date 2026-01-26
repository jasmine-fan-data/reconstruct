# -*- coding: utf-8 -*-

import re
import zipfile
import shutil
import asyncio
import traceback
from pathlib import Path
from urllib.parse import urlparse
from loguru import logger
from minio import Minio
from minio.error import S3Error
from concurrent.futures import ThreadPoolExecutor

from .config_manager import ConfigManager
from ..utils.obs_utils import parse_endpoint_url


class MinioClient:
    """MinIO客户端（异步版本）"""

    # 线程池用于执行同步I/O操作
    _executor = ThreadPoolExecutor(max_workers=20, thread_name_prefix="minio_worker")

    def __init__(self):
        self.config = ConfigManager()
        self.minio_config = self.config.minio_config
        self._client = None
        self._client_lock = asyncio.Lock()
        self._download_lock = asyncio.Lock()

    @property
    def client(self) -> Minio:
        """获取MinIO客户端（同步属性）"""
        if self._client is None:
            # 只在初始化时需要同步锁
            import threading
            lock = threading.RLock()
            with lock:
                if self._client is None:
                    endpoint = self.minio_config['endpoint']
                    access_key = self.minio_config['access_key']
                    secret_key = self.minio_config['secret_key']
                    secure = self.minio_config.get('secure', False)

                    logger.info(f"初始化存储客户端配置:")
                    logger.info(f"  - endpoint: {endpoint}")
                    logger.info(f"  - bucket: {self.minio_config.get('bucket_name')}")
                    logger.info(f"  - secure: {secure}")

                    clean_endpoint, clean_bucket = parse_endpoint_url(endpoint)

                    if clean_bucket and clean_bucket != self.minio_config.get('bucket_name'):
                        logger.info(f"从端点解析出存储桶名: {clean_bucket}")
                        self.minio_config['bucket_name'] = clean_bucket

                    logger.info(f"使用端点: {clean_endpoint}")

                    try:
                        self._client = Minio(
                            endpoint=clean_endpoint,
                            access_key=access_key,
                            secret_key=secret_key,
                            secure=secure
                        )

                        logger.info("测试存储连接...")
                        buckets = self._client.list_buckets()
                        bucket_names = [b.name for b in buckets]

                        target_bucket = self.minio_config['bucket_name']
                        if target_bucket not in bucket_names:
                            logger.warning(f"目标存储桶 '{target_bucket}' 不存在于可用存储桶中")

                    except Exception as e:
                        logger.error(f"初始化存储客户端失败: {e}")
                        raise
        return self._client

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
                clean_endpoint = f"{clean_endpoint}"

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

    async def download_operator(self, zip_name: str, extract_dir: Path, temp_dir: Path,
                                published_path: str = None) -> bool:
        """异步下载并解压算子"""
        try:
            # 异步创建目录
            await self._async_create_dirs(temp_dir, extract_dir)

            local_zip_path = temp_dir / zip_name
            bucket_name = self.minio_config['bucket_name']

            # 获取 operators_path 配置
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

            # 异步执行MinIO下载
            await self._async_fget_object(
                bucket_name=bucket_name,
                object_name=object_path,
                file_path=str(local_zip_path),
            )

            # 异步解压
            await self._async_unzip_without_top_level(local_zip_path, extract_dir)

            # 异步文件清理
            await self._async_cleanup_files(local_zip_path, temp_dir)

            logger.info(f"算子异步下载解压成功: {zip_name}")
            return True

        except S3Error as e:
            logger.error(f"存储下载失败: {e}")
            if hasattr(e, 'code'):
                logger.error(f"错误代码: {e.code}")
            if hasattr(e, 'message'):
                logger.error(f"错误消息: {e.message}")
            logger.error(f"详细信息 - bucket: {bucket_name}, object_path: {object_path}, published_path: {published_path}")
            return False
        except Exception as e:
            logger.error(f"异步下载解压过程失败: {zip_name}, error: {e}")
            logger.error(f"详细堆栈: {traceback.format_exc()}")
            return False

    async def _async_create_dirs(self, *dirs):
        """异步创建目录"""
        loop = asyncio.get_event_loop()

        def create_dir_sync(dir_path: Path):
            """同步创建目录的函数"""
            dir_path.mkdir(parents=True, exist_ok=True)

        for dir_path in dirs:
            if not dir_path.exists():
                await loop.run_in_executor(
                    self._executor,
                    create_dir_sync,
                    dir_path
                )

    async def _async_fget_object(self, bucket_name: str, object_name: str, file_path: str):
        """异步执行fget_object"""
        loop = asyncio.get_event_loop()
        client = self.client

        def download_sync():
            """同步下载函数"""
            return client.fget_object(
                bucket_name=bucket_name,
                object_name=object_name,
                file_path=file_path,
            )

        await loop.run_in_executor(
            self._executor,
            download_sync
        )

    async def _async_unzip_without_top_level(self, zip_path: Path, extract_dir: Path):
        """异步解压操作"""
        loop = asyncio.get_event_loop()

        await loop.run_in_executor(
            self._executor,
            self._sync_unzip_without_top_level,
            zip_path,
            extract_dir
        )

    def _sync_unzip_without_top_level(self, zip_path: Path, extract_dir: Path):
        """同步解压操作（在线程池中执行）"""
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
                        shutil.copyfileobj(src, dst)

    async def _async_cleanup_files(self, *paths):
        """异步清理文件或目录"""
        loop = asyncio.get_event_loop()

        def unlink_sync(path: Path):
            """同步删除文件"""
            if path.exists() and path.is_file():
                path.unlink()

        def rmtree_sync(path: Path):
            """同步删除目录"""
            if path.exists() and path.is_dir():
                shutil.rmtree(path, ignore_errors=True)

        for path in paths:
            if path.exists():
                if path.is_file():
                    await loop.run_in_executor(
                        self._executor,
                        unlink_sync,
                        path
                    )
                else:
                    await loop.run_in_executor(
                        self._executor,
                        rmtree_sync,
                        path
                    )

    async def health_check(self) -> bool:
        """异步健康检查：只检查配置的存储桶"""
        try:
            client = self.client
            bucket_name = self.minio_config.get('bucket_name')

            if not bucket_name:
                logger.error("配置中未找到存储桶名称")
                return False

            # 异步检查连接和存储桶
            loop = asyncio.get_event_loop()

            def list_buckets_sync():
                """同步列出存储桶"""
                return client.list_buckets()

            buckets = await loop.run_in_executor(
                self._executor,
                list_buckets_sync
            )

            found_bucket = False
            for bucket in buckets:
                if bucket.name == bucket_name:
                    found_bucket = True
                    break

            if found_bucket:
                logger.info(f"存储桶 '{bucket_name}' 连接正常")
                return True
            else:
                logger.error(f"配置的存储桶 '{bucket_name}' 不存在")
                return False

        except Exception as e:
            logger.error(f"存储健康检查失败: {e}")
            return False

    def get_client_info(self) -> dict:
        """获取客户端信息，用于调试"""
        return {
            "endpoint": self.minio_config.get('endpoint'),
            "bucket_name": self.minio_config.get('bucket_name'),
            "access_key": self.minio_config.get('access_key')[:5] + "..." if self.minio_config.get(
                'access_key') else None,
            "secure": self.minio_config.get('secure'),
            "operators_path": self.minio_config.get('operators_path')
        }