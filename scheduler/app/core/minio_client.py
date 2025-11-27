import zipfile
import shutil
from pathlib import Path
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
        """获取MinIO客户端"""
        if self._client is None:
            self._client = Minio(
                endpoint=self.minio_config['endpoint'],
                access_key=self.minio_config['access_key'],
                secret_key=self.minio_config['secret_key'],
                secure=self.minio_config.get('secure', False)
            )
        return self._client

    def download_operator(self, zip_name: str, extract_dir: Path, temp_dir: Path, published_path: str = None) -> bool:
        """下载并解压算子"""
        try:
            # 创建临时目录
            temp_dir.mkdir(parents=True, exist_ok=True)
            local_zip_path = temp_dir / zip_name

            # 优先使用传入的 published_path
            object_path = published_path
            if not object_path:
                object_path = f"{self.minio_config['operators_path']}/{zip_name}"

            logger.info(f"下载算子: {object_path} -> {local_zip_path}")

            self.client.fget_object(
                bucket_name=self.minio_config['bucket_name'],
                object_name=object_path,
                file_path=str(local_zip_path),
            )

            # 解压（去掉顶层目录）
            self._unzip_without_top_level(local_zip_path, extract_dir)

            # 清理临时ZIP文件
            local_zip_path.unlink(missing_ok=True)
            temp_dir.rmdir()

            return True

        except S3Error as e:
            logger.error(f"MinIO下载失败: {object_path}, S3Error: {e}")
            return False
        except Exception as e:
            logger.error(f"下载解压过程失败: {zip_name}, error: {e}")
            return False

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
            self.client.list_buckets()
            return True
        except Exception as e:
            logger.error(f"MinIO健康检查失败: {e}")
            return False