import zipfile
import shutil
import re
from pathlib import Path
from urllib.parse import urlparse
from loguru import logger
from minio import Minio
from minio.error import S3Error

from .config_manager import ConfigManager


class MinioClient:
    def __init__(self):
        self.config = ConfigManager()
        self.minio_config = self.config.minio_config
        self._client = None

    @property
    def client(self) -> Minio:
        """获取MinIO客户端，兼容S3协议"""
        if self._client is None:
            endpoint = self.minio_config['endpoint']
            access_key = self.minio_config['access_key']
            secret_key = self.minio_config['secret_key']
            secure = self.minio_config.get('secure', False)

            # 日志输出当前配置
            logger.info(f"初始化存储客户端配置:")
            logger.info(f"  - endpoint: {endpoint}")
            logger.info(f"  - bucket: {self.minio_config.get('bucket_name')}")
            logger.info(f"  - secure: {secure}")

            # 处理端点格式，使其兼容S3
            clean_endpoint, clean_bucket = self._parse_endpoint_for_s3(endpoint, self.minio_config.get('bucket_name'))

            # 如果从端点中解析出了存储桶，更新配置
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

                # 测试连接
                logger.info("测试存储连接...")
                buckets = self._client.list_buckets()
                bucket_names = [b.name for b in buckets]
                logger.info(f"可用的存储桶: {bucket_names}")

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

        # 如果没有协议头，添加一个（便于解析）
        if not endpoint.startswith(('http://', 'https://')):
            endpoint = f'http://{endpoint}'

        try:
            parsed = urlparse(endpoint)

            # 提取主机部分（不含路径）
            clean_endpoint = parsed.netloc

            # 如果有端口号，保留
            if parsed.port:
                clean_endpoint = f"{parsed.hostname}:{parsed.port}"
            else:
                clean_endpoint = parsed.hostname

            # 如果有协议头且是https，设置secure
            if parsed.scheme == 'https':
                self.minio_config['secure'] = True
                # 如果secure配置为false但端点是https，仍然需要使用https
                clean_endpoint = f"{clean_endpoint}"

            # 检查路径中是否包含存储桶名（某些S3兼容服务可能这样）
            bucket_from_path = None
            if parsed.path and parsed.path != '/':
                path_parts = parsed.path.strip('/').split('/')
                if path_parts:
                    # 第一个路径部分可能是存储桶名
                    bucket_candidate = path_parts[0]
                    # 简单验证：存储桶名通常符合特定格式
                    if re.match(r'^[a-z0-9][a-z0-9\.\-]{1,61}[a-z0-9]$', bucket_candidate):
                        bucket_from_path = bucket_candidate
                        logger.debug(f"从端点路径中发现存储桶名: {bucket_from_path}")

            # 确定最终使用的存储桶
            final_bucket = bucket_from_path or default_bucket

            return clean_endpoint, final_bucket

        except Exception as e:
            logger.warning(f"解析端点URL失败 {original_endpoint}: {e}")
            # 如果解析失败，返回原端点
            return original_endpoint, default_bucket

    def download_operator(self, zip_name: str, extract_dir: Path, temp_dir: Path, published_path: str = None) -> bool:
        """下载并解压算子，兼容S3协议"""
        try:
            # 创建临时目录
            temp_dir.mkdir(parents=True, exist_ok=True)
            local_zip_path = temp_dir / zip_name

            # 获取存储桶配置
            bucket_name = self.minio_config['bucket_name']

            # 处理对象路径
            if published_path:
                # published_path可能是完整路径，需要解析
                object_path = self._parse_object_path(published_path, bucket_name)
            else:
                # 默认路径
                operators_path = self.minio_config.get('operators_path', 'operators')
                object_path = f"{operators_path}/{zip_name}"

            logger.info(f"下载算子: bucket={bucket_name}, object={object_path} -> {local_zip_path}")

            # 使用修改后的客户端下载
            client = self.client

            try:
                # 尝试下载文件
                client.fget_object(
                    bucket_name=bucket_name,
                    object_name=object_path,
                    file_path=str(local_zip_path),
                )
            except S3Error as e:
                # 如果是S3错误，尝试其他可能的路径格式
                logger.warning(f"首次下载失败: {e}")

                # 尝试不包含operators_path的直接路径
                if operators_path and object_path.startswith(f"{operators_path}/"):
                    alternative_path = object_path[len(operators_path) + 1:]
                    logger.info(f"尝试替代路径: {alternative_path}")

                    client.fget_object(
                        bucket_name=bucket_name,
                        object_name=alternative_path,
                        file_path=str(local_zip_path),
                    )
                else:
                    raise

            # 解压（去掉顶层目录）
            self._unzip_without_top_level(local_zip_path, extract_dir)

            # 清理临时ZIP文件
            local_zip_path.unlink(missing_ok=True)
            temp_dir.rmdir()

            logger.info(f"算子下载解压成功: {zip_name}")
            return True

        except S3Error as e:
            logger.error(f"存储下载失败: {e}")
            # 详细错误信息
            if hasattr(e, 'code'):
                logger.error(f"错误代码: {e.code}")
            if hasattr(e, 'message'):
                logger.error(f"错误消息: {e.message}")
            return False
        except Exception as e:
            logger.error(f"下载解压过程失败: {zip_name}, error: {e}")
            import traceback
            logger.error(f"详细堆栈: {traceback.format_exc()}")
            return False

    def _parse_object_path(self, published_path: str, default_bucket: str) -> str:
        """
        解析发布路径，支持多种格式：
        1. "operators/xxx.zip" - 相对路径
        2. "/bucket/operators/xxx.zip" - 带桶名的路径
        3. "bucket/operators/xxx.zip" - 带桶名无斜杠
        """
        if not published_path:
            return published_path

        # 移除开头的斜杠
        published_path = published_path.lstrip('/')

        # 如果路径以存储桶名开头，移除它
        if published_path.startswith(f"{default_bucket}/"):
            return published_path[len(default_bucket) + 1:]

        return published_path

    def _unzip_without_top_level(self, zip_path: Path, extract_dir: Path):
        """解压时去掉顶层目录"""
        extract_dir.mkdir(parents=True, exist_ok=True)

        with zipfile.ZipFile(zip_path, 'r') as zip_ref:
            members = zip_ref.infolist()

            # 找到顶层目录
            top_level_dirs = {
                m.filename.split('/')[0]
                for m in members
                if m.filename.count('/') > 0
            }

            # 如果只有一个顶层文件夹，则去掉
            strip_prefix = ""
            if len(top_level_dirs) == 1:
                strip_prefix = list(top_level_dirs)[0] + "/"

            for m in members:
                filename = m.filename

                # 去掉第一层目录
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

    def health_check(self) -> bool:
        """健康检查"""
        try:
            client = self.client
            buckets = client.list_buckets()
            logger.info(f"存储连接正常，共 {len(list(buckets))} 个存储桶")
            return True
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