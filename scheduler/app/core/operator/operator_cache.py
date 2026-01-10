# -*- coding: utf-8 -*-

import asyncio
import time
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
    _lock = asyncio.Lock()
    _download_locks: Dict[str, asyncio.Lock] = {}
    _cache_dir_lock = asyncio.Lock()
    _downloading_lock = asyncio.Lock()

    def __new__(cls):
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
        if not self.cache_dir.exists():
            self.cache_dir.mkdir(parents=True, exist_ok=True)

        # 正在下载的算子集合
        self._downloading_operators: Set[str] = set()

        logger.info(f"算子缓存管理器初始化完成")
        logger.info(f"缓存目录: {self.cache_dir}")

    async def get_operator_path(self, operator_code: str, operator_version: Optional[str] = None) -> Optional[Path]:
        """
        根据算子代码和版本获取算子路径
        """
        if not operator_code:
            logger.error("operator_code 为空")
            return None

        # 生成缓存键
        cache_key = self._get_cache_key(operator_code, operator_version)
        logger.info(f"获取算子路径 - operator_code: {operator_code}, version: {operator_version}, cache_key: {cache_key}")

        # 首先尝试在缓存目录中查找
        local_operator_dir = self.cache_dir / cache_key

        # 异步检查目录
        async with self._cache_dir_lock:
            if local_operator_dir.exists() and await self._async_is_valid_operator_dir(local_operator_dir):
                logger.info(f"使用本地缓存算子: {cache_key}")
                return local_operator_dir

        # 检查是否启用 OBS 下载
        enable_obs_download = self.config_accessor.is_feature_enabled('obs_download')
        if not enable_obs_download:
            logger.error(f"OBS下载已禁用，本地未找到算子: {operator_code}, 版本: {operator_version or 'default'}")
            return None

        # 本地不存在，需要异步下载
        return await self._async_download_operator(operator_code, operator_version, cache_key)

    async def _async_download_operator(self, operator_code: str, operator_version: Optional[str], cache_key: str) -> \
    Optional[Path]:
        """异步算子下载"""
        # 获取或创建该算子的下载锁
        async with self._lock:
            if operator_code not in self._download_locks:
                self._download_locks[operator_code] = asyncio.Lock()

        download_lock = self._download_locks[operator_code]

        async with download_lock:
            # 双重检查，防止并发时重复下载
            local_operator_dir = self.cache_dir / cache_key
            async with self._cache_dir_lock:
                if local_operator_dir.exists() and await self._async_is_valid_operator_dir(local_operator_dir):
                    logger.info(f"并发下载后使用本地缓存算子: {operator_code}")
                    return local_operator_dir

            # 标记为正在下载
            async with self._downloading_lock:
                if operator_code in self._downloading_operators:
                    logger.warning(f"算子 {operator_code} 正在被其他协程下载，等待...")
                    # 等待其他协程下载完成
                    while operator_code in self._downloading_operators:
                        await asyncio.sleep(0.1)
                    # 再次检查是否下载完成
                    async with self._cache_dir_lock:
                        if local_operator_dir.exists() and await self._async_is_valid_operator_dir(local_operator_dir):
                            return local_operator_dir

                self._downloading_operators.add(operator_code)

            try:
                # 构建下载路径
                zip_name = self._build_zip_name(operator_code, operator_version)
                published_path = self._build_published_path(operator_code, operator_version)

                logger.info(f"开始异步下载算子: {operator_code}, version: {operator_version}, zip: {zip_name}")

                # 异步下载
                success = await self._async_download_and_extract_operator(
                    zip_name=zip_name,
                    cache_key=cache_key,
                    published_path=published_path
                )

                if success:
                    logger.info(f"算子异步下载成功: {operator_code}, 版本: {operator_version or 'default'}")
                    return local_operator_dir
                else:
                    logger.error(f"算子异步下载失败: {operator_code}")
                    return None

            except Exception as e:
                logger.error(f"算子下载过程中发生异常: {operator_code}, error: {e}")
                return None
            finally:
                # 移除下载标记
                async with self._downloading_lock:
                    self._downloading_operators.discard(operator_code)

    def _build_zip_name(self, operator_code: str, operator_version: Optional[str]) -> str:
        """构建zip文件名"""
        return PathUtils.build_zip_name(operator_code, operator_version)

    def _build_published_path(self, operator_code: str, operator_version: Optional[str]) -> str:
        """构建发布路径"""
        operators_path = self.config_accessor.get_minio_value('operators_path', 'operators')
        zip_name = self._build_zip_name(operator_code, operator_version)
        return f"{operators_path}/{zip_name}"

    async def _async_download_and_extract_operator(self, zip_name: str, cache_key: str, published_path: str) -> bool:
        """异步下载并解压算子"""
        max_retries = self.config_accessor.get_cache_value('max_retries', 3)
        retry_interval = self.config_accessor.get_cache_value('retry_interval', 1.0)

        extract_dir = self.cache_dir / cache_key
        # 使用任务ID创建唯一的临时目录
        import asyncio
        task_id = id(asyncio.current_task())
        temp_suffix = f"_temp_{task_id}_{int(time.time() * 1000)}"
        temp_cache_key = f"{cache_key}{temp_suffix}"
        temp_dir = self.cache_dir / temp_cache_key

        logger.info(f"[{cache_key}] 异步下载算子，zip_name: {zip_name}, published_path: {published_path}")

        for attempt in range(1, max_retries + 1):
            logger.info(f"[{cache_key}] 异步下载尝试 {attempt}/{max_retries}")

            try:
                # 异步清理临时目录
                await self._async_safe_delete(temp_dir)

                # 从MinIO异步下载
                success = await self.minio_client.download_operator(
                    zip_name=zip_name,
                    extract_dir=extract_dir,
                    temp_dir=temp_dir,
                    published_path=published_path
                )

                if success:
                    # 异步验证解压结果
                    if await self._async_is_valid_operator_dir(extract_dir):
                        logger.info(f"[{cache_key}] 异步下载并验证成功")
                        return True
                    else:
                        logger.warning(f"[{cache_key}] 解压结果验证失败")
                        await self._async_safe_delete(extract_dir)

            except Exception as e:
                logger.error(f"[{cache_key}] 异步下载尝试 {attempt} 失败: {e}")

            # 异步清理失败的文件
            await self._async_safe_delete(extract_dir)
            await self._async_safe_delete(temp_dir)

            if attempt < max_retries:
                logger.info(f"[{cache_key}] 等待 {retry_interval} 秒后重试...")
                await asyncio.sleep(retry_interval)

        logger.error(f"[{cache_key}] 达到最大重试次数，下载失败")
        return False

    async def _async_safe_delete(self, path: Path) -> bool:
        """异步安全删除文件或目录"""
        if not path.exists():
            return True

        try:
            loop = asyncio.get_event_loop()
            if path.is_file():
                await loop.run_in_executor(None, path.unlink)
            else:
                import shutil
                await loop.run_in_executor(None, lambda: shutil.rmtree(path, ignore_errors=True))
            logger.debug(f"已异步删除: {path}")
            return True
        except Exception as e:
            logger.warning(f"异步删除失败: {path}, error: {e}")
            return False

    def _get_cache_key(self, operator_code: str, operator_version: Optional[str]) -> str:
        """生成缓存键"""
        return PathUtils.parse_cache_key(operator_code, operator_version)

    async def _async_is_valid_operator_dir(self, operator_dir: Path) -> bool:
        """异步检查算子目录是否有效"""
        if not operator_dir.exists() or not operator_dir.is_dir():
            return False

        required_files = ['main.py', 'operator.yml']

        # 异步检查文件是否存在
        loop = asyncio.get_event_loop()
        for file in required_files:
            file_path = operator_dir / file
            exists = await loop.run_in_executor(None, file_path.exists)
            if not exists:
                logger.debug(f"算子目录 {operator_dir} 缺少文件: {file}")
                return False

        operator_yml_path = operator_dir / "operator.yml"
        try:
            # 异步读取文件
            loop = asyncio.get_event_loop()
            content = await loop.run_in_executor(
                None,
                lambda: operator_yml_path.read_text(encoding='utf-8')
            )
            config = yaml.safe_load(content)
            if not config:
                logger.debug(f"算子目录 {operator_dir} 的 operator.yml 为空")
                return False
        except Exception as e:
            logger.debug(f"算子目录 {operator_dir} 的 operator.yml 解析失败: {e}")
            return False

        return True