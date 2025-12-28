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

            logger.info(f"初始化存储客户端配置:")
            logger.info(f"  - endpoint: {endpoint}")
            logger.info(f"  - bucket: {self.minio_config.get('bucket_name')}")
            logger.info(f"  - secure: {secure}")

            clean_endpoint, clean_bucket = self._parse_endpoint_for_s3(endpoint, self.minio_config.get('bucket_name'))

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

    def download_operator(self, zip_name: str, extract_dir: Path, temp_dir: Path, published_path: str = None) -> bool:
        """下载并解压算子，兼容S3协议"""
        try:
            temp_dir.mkdir(parents=True, exist_ok=True)
            local_zip_path = temp_dir / zip_name
            bucket_name = self.minio_config['bucket_name']

            # 获取 operators_path 配置
            operators_path = self.minio_config.get('operators_path', 'operators')

            if published_path:
                if published_path.startswith(f"{bucket_name}/"):
                    object_path = published_path[len(bucket_name) + 1:]
                elif operators_path and published_path.startswith(f"{operators_path}/"):
                    object_path = published_path
                elif '/' in published_path:
                    object_path = published_path
                else:
                    # 新格式：operators/{operator_code}_{version}.zip
                    object_path = published_path
                    if not object_path.startswith(f"{operators_path}/"):
                        object_path = f"{operators_path}/{object_path}"
            else:
                object_path = f"{operators_path}/{zip_name}"

            logger.info(f"下载算子: bucket={bucket_name}, object={object_path} -> {local_zip_path}")
            logger.info(f"原始published_path: {published_path}, operators_path: {operators_path}")

            client = self.client

            try:
                client.fget_object(
                    bucket_name=bucket_name,
                    object_name=object_path,
                    file_path=str(local_zip_path),
                )
            except S3Error as e:
                logger.warning(f"首次下载失败: {e}")

                # 尝试替代路径：去掉 operators_path 前缀
                if operators_path and object_path.startswith(f"{operators_path}/"):
                    alternative_path = object_path[len(operators_path) + 1:]
                    logger.info(f"尝试替代路径: {alternative_path}")

                    try:
                        client.fget_object(
                            bucket_name=bucket_name,
                            object_name=alternative_path,
                            file_path=str(local_zip_path),
                        )
                    except S3Error as e2:
                        logger.error(f"替代路径也失败: {e2}")
                        # 重新抛出原始异常，保持错误信息一致
                        raise e

            self._unzip_without_top_level(local_zip_path, extract_dir)

            local_zip_path.unlink(missing_ok=True)
            temp_dir.rmdir()

            logger.info(f"算子下载解压成功: {zip_name}")
            return True

        except S3Error as e:
            logger.error(f"存储下载失败: {e}")
            if hasattr(e, 'code'):
                logger.error(f"错误代码: {e.code}")
            if hasattr(e, 'message'):
                logger.error(f"错误消息: {e.message}")
            # 记录详细信息，帮助调试
            logger.error(f"详细信息 - bucket: {bucket_name}, object_path: {object_path}, published_path: {published_path}")
            return False
        except Exception as e:
            logger.error(f"下载解压过程失败: {zip_name}, error: {e}")
            import traceback
            logger.error(f"详细堆栈: {traceback.format_exc()}")
            return False

    def _parse_object_path(self, published_path: str, default_bucket: str, operators_path: str) -> str:
        """
        解析发布路径，支持多种格式：
        1. "operators/answer_aggregator_1_0_1.zip" - 新扁平化格式
        2. "operators/xxx.zip" - 旧相对路径
        3. "operators/1.0.1/xxx.zip" - 旧带版本的路径
        4. "/bucket/operators/xxx.zip" - 带桶名的路径
        5. "bucket/operators/xxx.zip" - 带桶名无斜杠
        """
        if not published_path:
            return published_path

        published_path = published_path.lstrip('/')

        if published_path.startswith(f"{default_bucket}/"):
            return published_path[len(default_bucket) + 1:]

        # 如果路径已经包含 operators_path，直接使用
        if operators_path and published_path.startswith(f"{operators_path}/"):
            return published_path

        # 否则加上 operators_path
        return f"{operators_path}/{published_path}"

    def _unzip_without_top_level(self, zip_path: Path, extract_dir: Path):
        """解压时去掉顶层目录"""
        extract_dir.mkdir(parents=True, exist_ok=True)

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
