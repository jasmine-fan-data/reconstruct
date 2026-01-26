# -*- coding: utf-8 -*-

import asyncio
import time
import json
from pathlib import Path
from typing import Optional, Dict, Set
from loguru import logger
import shutil

from ..common.config_accessor import ConfigAccessor
from ..common.minio_client import MinioClient
from ..utils.path_utils import PathUtils
from ..utils.hash_utils import HashUtils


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

    async def get_operator_path(self, operator_code: str, operator_version: Optional[str] = None,
                                expected_hash: Optional[str] = None) -> Optional[Path]:
        """
        根据算子代码和版本获取算子路径
        """
        if not operator_code:
            logger.error("operator_code 为空")
            return None

        # 生成缓存键
        cache_key = self._get_cache_key(operator_code, operator_version)
        logger.info(
            f"获取算子路径 - operator_code: {operator_code}, version: {operator_version}, cache_key: {cache_key}, expected_hash: {expected_hash or '未提供'}")

        # 首先尝试在缓存目录中查找
        local_operator_dir = self.cache_dir / cache_key

        # 异步检查目录
        async with self._cache_dir_lock:
            if local_operator_dir.exists() and await self._async_is_valid_operator_dir(local_operator_dir):

                # 检查元数据文件是否存在
                meta_file = local_operator_dir / '.operator_meta.json'
                if not meta_file.exists():
                    logger.warning(f"算子元数据文件不存在，跳过哈希检查直接使用: {cache_key}")
                    return local_operator_dir

                # 只有存在哈希值时才检查
                if expected_hash:
                    is_hash_valid = await self._async_check_operator_hash(local_operator_dir, expected_hash)
                    if is_hash_valid:
                        logger.info(f"使用本地缓存算子: {cache_key}, 哈希值匹配")
                        return local_operator_dir
                    else:
                        logger.warning(f"本地缓存算子哈希值不匹配: {cache_key}, 期望={expected_hash}")
                        return local_operator_dir
                else:
                    logger.info(f"使用本地缓存算子: {cache_key} (未提供哈希值，跳过校验)")
                    return local_operator_dir

        # 检查是否启用 OBS 下载
        enable_obs_download = self.config_accessor.is_feature_enabled('obs_download')
        if not enable_obs_download:
            logger.warning(f"OBS下载已禁用，本地未找到算子: {operator_code}, 版本: {operator_version or 'default'}")
            if not local_operator_dir.exists():
                local_operator_dir.mkdir(parents=True, exist_ok=True)
            return local_operator_dir

        # 本地不存在，需要异步下载
        return await self._async_download_operator(operator_code, operator_version, cache_key, expected_hash)

    async def _async_download_operator(self, operator_code: str, operator_version: Optional[str], cache_key: str,
                                       expected_hash: Optional[str] = None) -> Optional[Path]:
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
                    # 检查哈希值
                    if expected_hash:
                        is_hash_valid = await self._async_check_operator_hash(local_operator_dir, expected_hash)
                        if is_hash_valid:
                            logger.info(f"并发下载后使用本地缓存算子: {operator_code}, 哈希值匹配")
                            return local_operator_dir
                    else:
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
                            if expected_hash:
                                is_hash_valid = await self._async_check_operator_hash(local_operator_dir, expected_hash)
                                if is_hash_valid:
                                    return local_operator_dir
                            else:
                                return local_operator_dir

                self._downloading_operators.add(operator_code)

            try:
                # 构建下载路径
                zip_name = self._build_zip_name(operator_code, operator_version)
                published_path = self._build_published_path(operator_code, operator_version)

                logger.info(
                    f"开始异步下载算子: {operator_code}, version: {operator_version}, zip: {zip_name}, 期望哈希: {expected_hash or '未提供'}")

                # 异步下载
                success = await self._async_download_and_extract_operator(
                    zip_name=zip_name,
                    cache_key=cache_key,
                    published_path=published_path,
                    expected_hash=expected_hash,
                    operator_code=operator_code,
                    operator_version=operator_version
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

    async def _async_download_and_extract_operator(self, zip_name: str, cache_key: str, published_path: str,
                                                   expected_hash: Optional[str] = None,
                                                   operator_code: Optional[str] = None,
                                                   operator_version: Optional[str] = None) -> bool:
        """异步下载并解压算子"""
        max_retries = self.config_accessor.get_cache_value('max_retries', 3)
        retry_interval = self.config_accessor.get_cache_value('retry_interval', 1.0)

        extract_dir = self.cache_dir / cache_key
        # 使用任务ID创建唯一的临时目录
        task_id = id(asyncio.current_task())
        temp_suffix = f"_temp_{task_id}_{int(time.time() * 1000)}"
        temp_cache_key = f"{cache_key}{temp_suffix}"
        temp_dir = self.cache_dir / temp_cache_key

        logger.info(
            f"[{cache_key}] 异步下载算子，zip_name: {zip_name}, published_path: {published_path}, 期望哈希: {expected_hash or '未提供'}")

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
                    # 计算zip文件的哈希值
                    zip_file_path = temp_dir / zip_name
                    actual_hash = None

                    if zip_file_path.exists():
                        loop = asyncio.get_event_loop()
                        actual_hash = await loop.run_in_executor(
                            None,
                            lambda: HashUtils.calculate_file_md5(zip_file_path)
                        )

                        logger.info(f"[{cache_key}] zip文件实际哈希值: {actual_hash}")

                    # 如果提供了期望哈希，进行验证
                    if expected_hash and actual_hash:
                        if actual_hash.lower() != expected_hash.lower():
                            logger.error(f"[{cache_key}] zip文件哈希值不匹配: 期望={expected_hash}, 实际={actual_hash}")
                            # 哈希不匹配，清理目录以便重试
                            await self._async_safe_delete(extract_dir)
                            await self._async_safe_delete(temp_dir)
                            continue
                        else:
                            logger.info(f"[{cache_key}] zip文件哈希值验证通过: {actual_hash}")

                    # 异步验证解压结果
                    if await self._async_is_valid_operator_dir(extract_dir):
                        # 创建元数据文件（总是创建，即使没有哈希值）
                        if operator_code:
                            hash_to_store = expected_hash or actual_hash
                            await self._async_create_metadata_file(extract_dir, operator_code, operator_version,
                                                                   hash_to_store)

                        logger.info(f"[{cache_key}] 异步下载并验证成功")
                        return True
                    else:
                        logger.warning(f"[{cache_key}] 解压结果验证失败")
                        # 校验失败，不删除，保留以便调试
                        await self._async_safe_delete(temp_dir)

            except Exception as e:
                logger.error(f"[{cache_key}] 异步下载尝试 {attempt} 失败: {e}")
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

        required_file = 'main.py'

        loop = asyncio.get_event_loop()

        # 首先检查当前目录是否有main.py
        main_py_path = operator_dir / required_file
        exists = await loop.run_in_executor(None, main_py_path.exists)

        if exists:
            logger.debug(f"算子目录 {operator_dir} 包含 {required_file}")
            return True

        # 如果没有找到，检查是否有子目录包含main.py
        logger.debug(f"算子目录 {operator_dir} 当前目录缺少 {required_file}，检查子目录...")

        # 列出目录内容
        try:
            items = await loop.run_in_executor(None, lambda: list(operator_dir.iterdir()))

            # 查找包含main.py的子目录
            for item in items:
                if item.is_dir():
                    sub_main_py = item / required_file
                    sub_exists = await loop.run_in_executor(None, sub_main_py.exists)

                    if sub_exists:
                        logger.info(f"发现 {required_file} 在子目录 {item} 中，正在校正目录结构...")

                        await self._async_adjust_directory_structure(operator_dir, item)

                        final_exists = await loop.run_in_executor(None, main_py_path.exists)
                        if final_exists:
                            logger.info(f"目录结构校正成功: {operator_dir}")
                            return True
                        else:
                            logger.warning(f"目录结构校正失败: {operator_dir}")
                            return False
        except Exception as e:
            logger.debug(f"检查算子目录 {operator_dir} 时发生异常: {e}")

        logger.debug(f"算子目录 {operator_dir} 缺少文件: {required_file}")
        return False

    async def _async_adjust_directory_structure(self, target_dir: Path, source_dir: Path):
        """异步调整目录结构：将source_dir中的内容移动到target_dir"""
        try:
            loop = asyncio.get_event_loop()

            # 获取source_dir中的所有内容
            items = await loop.run_in_executor(None, lambda: list(source_dir.iterdir()))

            # 移动每个文件/目录到target_dir
            for item in items:
                dest_path = target_dir / item.name

                if item.is_file():
                    await loop.run_in_executor(
                        None,
                        lambda src=item, dst=dest_path: shutil.move(str(src), str(dst))
                    )
                elif item.is_dir():
                    await loop.run_in_executor(
                        None,
                        lambda src=item, dst=dest_path: shutil.move(str(src), str(dst))
                    )

            # 删除空的source_dir
            await loop.run_in_executor(None, lambda: source_dir.rmdir())

            logger.info(f"目录结构调整完成: 从 {source_dir} 移动到 {target_dir}")

        except Exception as e:
            logger.error(f"调整目录结构失败: {target_dir} <- {source_dir}, error: {e}")
            raise

    async def _async_check_operator_hash(self, operator_dir: Path, expected_hash: str) -> bool:
        """
        异步检查算子目录的哈希值

        Args:
            operator_dir: 算子目录
            expected_hash: 预期的哈希值

        Returns:
            哈希值是否匹配
        """
        try:
            meta_file = operator_dir / '.operator_meta.json'
            if not meta_file.exists():
                logger.warning(f"算子元数据文件不存在: {meta_file}，跳过哈希检查直接使用")
                return True

            loop = asyncio.get_event_loop()
            content = await loop.run_in_executor(
                None,
                lambda: meta_file.read_text(encoding='utf-8')
            )
            meta_data = json.loads(content)

            cached_hash = meta_data.get('package_file_hash', '')

            if not cached_hash:
                logger.warning(f"算子元数据中没有哈希值: {operator_dir}，跳过哈希检查直接使用")
                return True

            logger.info(f"检查算子哈希值 - 缓存哈希={cached_hash}, 期望哈希={expected_hash}")
            return cached_hash.lower() == expected_hash.lower()

        except Exception as e:
            logger.warning(f"检查算子哈希值失败，跳过检查: {operator_dir}, error: {e}")
            return True

    async def _async_create_metadata_file(self, operator_dir: Path, operator_code: str,
                                          operator_version: Optional[str], package_hash: Optional[str]) -> bool:
        """
        异步创建算子元数据文件

        Args:
            operator_dir: 算子目录
            operator_code: 算子代码
            operator_version: 算子版本
            package_hash: 包文件哈希值

        Returns:
            是否创建成功
        """
        try:
            meta_data = {
                'operator_code': operator_code,
                'operator_version': operator_version or 'default',
                'package_file_hash': package_hash or '',
                'cached_time': time.strftime('%Y-%m-%d %H:%M:%S'),
                'cached_timestamp': int(time.time())
            }

            meta_file = operator_dir / '.operator_meta.json'

            loop = asyncio.get_event_loop()
            await loop.run_in_executor(
                None,
                lambda: meta_file.write_text(json.dumps(meta_data, ensure_ascii=False, indent=2), encoding='utf-8')
            )

            logger.info(f"创建算子元数据文件: {meta_file}, 哈希值: {package_hash or '未提供'}")
            return True

        except Exception as e:
            logger.error(f"创建算子元数据文件失败: {operator_dir}, error: {e}")
            return False