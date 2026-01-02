# -*- coding: utf-8 -*-

import time
import threading
from pathlib import Path
from typing import Optional, Dict, Set
from loguru import logger
import yaml

from ..common.config_accessor import ConfigAccessor
from ..common.minio_client import MinioClient
from ..common.utils import PathUtils


class OperatorCacheManager:
    """算子缓存管理器"""

    _instance = None
    _lock = threading.Lock()
    _download_locks: Dict[str, threading.RLock] = {}
    _cache_dir_lock = threading.RLock()

    def __new__(cls):
        if cls._instance is None:
            with cls._lock:
                if cls._instance is None:
                    cls._instance = super(OperatorCacheManager, cls).__new__(cls)
                    cls._instance._initialize()
        return cls._instance

    def _initialize(self):
        """初始化缓存管理器"""
        self.config_accessor = ConfigAccessor()
        self.minio_client = MinioClient()

        # 创建缓存目录
        cache_dir_config = self.config_accessor.get_cache_value('operators_dir', './operators_cache')
        self.cache_dir = Path(cache_dir_config)

        # 如果是相对路径，则基于项目根目录
        if not self.cache_dir.is_absolute():
            possible_roots = [
                Path(__file__).parent.parent.parent.parent,
                Path(__file__).parent.parent.parent,
                Path.cwd(),
            ]
            for root in possible_roots:
                candidate = root / self.cache_dir
                if candidate.exists() or root.exists():
                    self.cache_dir = candidate
                    break
            else:
                self.cache_dir = Path.cwd() / self.cache_dir

        # 目录创建
        with self._cache_dir_lock:
            if not self.cache_dir.exists():
                self.cache_dir.mkdir(parents=True, exist_ok=True)

        # 正在下载的算子集合
        self._downloading_operators: Set[str] = set()
        self._downloading_lock = threading.Lock()

        logger.info(f"算子缓存管理器初始化完成")
        logger.info(f"缓存目录: {self.cache_dir}")

    def get_operator_path(self, operator_code: str, operator_version: Optional[str] = None) -> Optional[Path]:
        """
        根据算子代码和版本获取算子路径（线程安全）
        """
        if not operator_code:
            logger.error("operator_code 为空")
            return None

        # 生成缓存键
        cache_key = self._get_cache_key(operator_code, operator_version)
        logger.info(f"获取算子路径 - operator_code: {operator_code}, version: {operator_version}, cache_key: {cache_key}")

        # 首先尝试在缓存目录中查找
        local_operator_dir = self.cache_dir / cache_key

        # 线程安全检查
        with self._cache_dir_lock:
            if local_operator_dir.exists() and self._is_valid_operator_dir(local_operator_dir):
                logger.info(f"使用本地缓存算子: {cache_key}")
                return local_operator_dir

        # 检查是否启用 OBS 下载
        enable_obs_download = self.config_accessor.is_feature_enabled('obs_download')
        if not enable_obs_download:
            logger.error(f"OBS下载已禁用，本地未找到算子: {operator_code}, 版本: {operator_version or 'default'}")
            return None

        # 本地不存在，需要下载
        return self._download_operator(operator_code, operator_version, cache_key)

    def _download_operator(self, operator_code: str, operator_version: Optional[str], cache_key: str) -> Optional[Path]:
        """线程安全的算子下载"""
        # 获取或创建该算子的下载锁
        with self._lock:
            if operator_code not in self._download_locks:
                self._download_locks[operator_code] = threading.RLock()

        download_lock = self._download_locks[operator_code]

        with download_lock:
            # 双重检查，防止并发时重复下载
            local_operator_dir = self.cache_dir / cache_key
            with self._cache_dir_lock:
                if local_operator_dir.exists() and self._is_valid_operator_dir(local_operator_dir):
                    logger.info(f"并发下载后使用本地缓存算子: {operator_code}")
                    return local_operator_dir

            # 标记为正在下载
            with self._downloading_lock:
                if operator_code in self._downloading_operators:
                    logger.warning(f"算子 {operator_code} 正在被其他线程下载，等待...")
                    # 等待其他线程下载完成
                    while operator_code in self._downloading_operators:
                        time.sleep(0.1)
                    # 再次检查是否下载完成
                    with self._cache_dir_lock:
                        if local_operator_dir.exists() and self._is_valid_operator_dir(local_operator_dir):
                            return local_operator_dir

                self._downloading_operators.add(operator_code)

            try:
                # 构建下载路径
                zip_name = self._build_zip_name(operator_code, operator_version)
                published_path = self._build_published_path(operator_code, operator_version)

                logger.info(f"开始下载算子: {operator_code}, version: {operator_version}, zip: {zip_name}")

                # 使用临时目录避免冲突
                temp_suffix = f"_{threading.get_ident()}_{int(time.time() * 1000)}"
                temp_cache_key = f"{cache_key}_temp{temp_suffix}"

                success = self._download_and_extract_operator(
                    zip_name=zip_name,
                    cache_key=cache_key,
                    published_path=published_path,
                    temp_cache_key=temp_cache_key
                )

                if success:
                    logger.info(f"算子下载成功: {operator_code}, 版本: {operator_version or 'default'}")
                    return local_operator_dir
                else:
                    logger.error(f"算子下载失败: {operator_code}")
                    return None

            except Exception as e:
                logger.error(f"算子下载过程中发生异常: {operator_code}, error: {e}")
                return None
            finally:
                # 移除下载标记
                with self._downloading_lock:
                    self._downloading_operators.discard(operator_code)

    def _build_zip_name(self, operator_code: str, operator_version: Optional[str]) -> str:
        """构建zip文件名"""
        return PathUtils.build_zip_name(operator_code, operator_version)

    def _build_published_path(self, operator_code: str, operator_version: Optional[str]) -> str:
        """构建发布路径"""
        operators_path = self.config_accessor.get_minio_value('operators_path', 'operators')
        zip_name = self._build_zip_name(operator_code, operator_version)
        return f"{operators_path}/{zip_name}"

    def _download_and_extract_operator(self, zip_name: str, cache_key: str, published_path: str,
                                       temp_cache_key: str) -> bool:
        """线程安全的下载并解压算子"""
        max_retries = self.config_accessor.get_cache_value('max_retries', 3)
        retry_interval = self.config_accessor.get_cache_value('retry_interval', 1.0)

        extract_dir = self.cache_dir / cache_key
        temp_dir = self.cache_dir / temp_cache_key

        logger.info(f"[{cache_key}] 下载算子，zip_name: {zip_name}, published_path: {published_path}")

        for attempt in range(1, max_retries + 1):
            logger.info(f"[{cache_key}] 下载尝试 {attempt}/{max_retries}")

            try:
                # 使用临时目录避免冲突
                PathUtils.safe_delete(temp_dir)

                # 从MinIO下载
                success = self.minio_client.download_operator(
                    zip_name=zip_name,
                    extract_dir=extract_dir,
                    temp_dir=temp_dir,
                    published_path=published_path
                )

                if success:
                    # 验证解压结果
                    if self._is_valid_operator_dir(extract_dir):
                        logger.info(f"[{cache_key}] 下载并验证成功")
                        return True
                    else:
                        logger.warning(f"[{cache_key}] 解压结果验证失败")
                        PathUtils.safe_delete(extract_dir)

            except Exception as e:
                logger.error(f"[{cache_key}] 下载尝试 {attempt} 失败: {e}")

            # 清理失败的文件
            PathUtils.safe_delete(extract_dir)
            PathUtils.safe_delete(temp_dir)

            if attempt < max_retries:
                logger.info(f"[{cache_key}] 等待 {retry_interval} 秒后重试...")
                time.sleep(retry_interval)

        logger.error(f"[{cache_key}] 达到最大重试次数，下载失败")
        return False

    def _get_cache_key(self, operator_code: str, operator_version: Optional[str]) -> str:
        """生成缓存键"""
        return PathUtils.parse_cache_key(operator_code, operator_version)

    def _is_valid_operator_dir(self, operator_dir: Path) -> bool:
        """检查算子目录是否有效"""
        if not operator_dir.exists() or not operator_dir.is_dir():
            return False

        required_files = ['main.py', 'operator.yml']
        for file in required_files:
            if not (operator_dir / file).exists():
                logger.debug(f"算子目录 {operator_dir} 缺少文件: {file}")
                return False

        operator_yml_path = operator_dir / "operator.yml"
        try:
            with open(operator_yml_path, 'r', encoding='utf-8') as f:
                config = yaml.safe_load(f)
                if not config:
                    logger.debug(f"算子目录 {operator_dir} 的 operator.yml 为空")
                    return False
        except Exception as e:
            logger.debug(f"算子目录 {operator_dir} 的 operator.yml 解析失败: {e}")
            return False

        return True