# -*- coding: utf-8 -*-

import asyncio
import time
import json
import tempfile
import shutil
from pathlib import Path
from typing import Optional, Dict, Set
from loguru import logger

from ..common.config_accessor import ConfigAccessor
from ..common.minio_client import MinioClient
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

        # 读取缓存配置
        self.enable_cache = self.config_accessor.get_cache_value('enable_cache', True)
        self.enable_cache_clean = self.config_accessor.get_cache_value('enable_cache_clean', False)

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
        logger.info(f"启用缓存: {self.enable_cache}, 启用清理: {self.enable_cache_clean}")

    async def get_operator_path(self,
                                operator_code: str,
                                operator_version: Optional[str] = None,
                                expected_hash: Optional[str] = None,
                                published_path: str = None) -> Optional[Path]:
        """根据 MinIO 上的发布路径获取算子路径"""
        if not operator_code:
            logger.error("operator_code 为空")
            return None

        if not published_path:
            logger.error("published_path 为空，无法下载算子")
            return None

        if not self.enable_cache:
            # 缓存禁用：下载到临时目录，用完即删
            return await self._download_to_temp(operator_code, operator_version, expected_hash, published_path)

        # 生成缓存键
        if operator_version:
            version_part = operator_version.replace('.', '_')
            cache_key = f"{operator_code}_{version_part}"
        else:
            cache_key = operator_code

        local_operator_dir = self.cache_dir / cache_key
        need_download = False

        async with self._cache_dir_lock:
            if local_operator_dir.exists() and await self._async_is_valid_operator_dir(local_operator_dir):
                meta_file = local_operator_dir / '.operator_meta.json'
                if expected_hash:
                    if not meta_file.exists():
                        logger.warning(f"算子元数据文件不存在，但期望哈希存在，将重新下载: {cache_key}")
                        need_download = True
                    else:
                        is_hash_valid = await self._async_check_operator_hash(local_operator_dir, expected_hash)
                        if is_hash_valid:
                            logger.info(f"使用本地缓存算子: {cache_key}, 哈希值匹配")
                            return local_operator_dir
                        else:
                            logger.warning(f"本地缓存算子哈希值不匹配: {cache_key}, 期望={expected_hash}，将重新下载")
                            need_download = True
                else:
                    logger.info(f"使用本地缓存算子: {cache_key} (未提供哈希值，跳过校验)")
                    return local_operator_dir
            else:
                need_download = True

        if need_download:
            enable_obs_download = self.config_accessor.is_feature_enabled('obs_download')
            if not enable_obs_download:
                # 如果禁止下载，但本地目录存在且有效（即使缺少元数据或哈希不匹配），则直接使用
                if local_operator_dir.exists() and await self._async_is_valid_operator_dir(local_operator_dir):
                    logger.warning(f"OBS下载已禁用，但本地存在有效算子目录，直接使用（忽略哈希校验）: {local_operator_dir}")
                    return local_operator_dir
                else:
                    logger.warning(f"需要下载算子但 OBS 下载已禁用，且本地无有效缓存: {operator_code}")
                    return None
            return await self._async_download_operator(
                operator_code, operator_version, cache_key, expected_hash, published_path
            )

        return local_operator_dir

    async def _download_to_temp(self,
                                operator_code: str,
                                operator_version: Optional[str] = None,
                                expected_hash: Optional[str] = None,
                                published_path: str = None) -> Optional[Path]:
        """下载算子到临时目录（缓存禁用时使用）"""
        temp_dir = Path(tempfile.mkdtemp(prefix=f"operator_{operator_code}_"))
        logger.info(f"创建临时算子目录: {temp_dir}")

        zip_name = Path(published_path).name

        success = await self._async_download_and_extract_operator(
            zip_name=zip_name,
            published_path=published_path,
            expected_hash=expected_hash,
            operator_code=operator_code,
            operator_version=operator_version,
            target_dir=temp_dir
        )

        if success:
            return temp_dir
        else:
            await self._async_safe_delete(temp_dir)
            return None

    async def release_operator_path(self, path: Path):
        """释放算子路径（仅当缓存禁用时删除临时目录）"""
        if not self.enable_cache and path and path.exists():
            await self._async_safe_delete(path)
            logger.debug(f"已删除临时算子目录: {path}")

    async def _async_download_operator(self,
                                       operator_code: str,
                                       operator_version: Optional[str],
                                       cache_key: str,
                                       expected_hash: Optional[str] = None,
                                       published_path: str = None) -> Optional[Path]:
        async with self._lock:
            if operator_code not in self._download_locks:
                self._download_locks[operator_code] = asyncio.Lock()

        download_lock = self._download_locks[operator_code]

        async with download_lock:
            local_operator_dir = self.cache_dir / cache_key

            # 双重检查：如果已存在且哈希匹配，直接返回（避免并发重复下载）
            async with self._cache_dir_lock:
                if local_operator_dir.exists() and await self._async_is_valid_operator_dir(local_operator_dir):
                    if expected_hash:
                        if await self._async_check_operator_hash(local_operator_dir, expected_hash):
                            logger.info(f"并发下载后使用本地缓存算子: {operator_code}, 哈希值匹配")
                            return local_operator_dir
                    else:
                        logger.info(f"并发下载后使用本地缓存算子: {operator_code}")
                        return local_operator_dir

            # 如果目录存在（可能是旧版本或不匹配），先删除
            if local_operator_dir.exists():
                logger.info(f"准备下载新版本，删除现有目录: {local_operator_dir}")
                await self._async_safe_delete(local_operator_dir)

            # 等待其他下载任务完成，避免重复下载
            while True:
                async with self._downloading_lock:
                    if operator_code not in self._downloading_operators:
                        self._downloading_operators.add(operator_code)
                        break
                # 释放锁后等待其他协程完成
                await asyncio.sleep(0.1)

            # 再次检查：等待期间其他协程可能已经完成了下载
            async with self._cache_dir_lock:
                if local_operator_dir.exists() and await self._async_is_valid_operator_dir(local_operator_dir):
                    if expected_hash:
                        if await self._async_check_operator_hash(local_operator_dir, expected_hash):
                            logger.info(f"等待期间其他协程已完成下载，使用现有缓存: {operator_code}")
                            return local_operator_dir
                    else:
                        logger.info(f"等待期间其他协程已完成下载，使用现有缓存: {operator_code}")
                        return local_operator_dir

            try:
                zip_name = Path(published_path).name
                logger.info(
                    f"开始异步下载算子: {operator_code}, version: {operator_version}, "
                    f"published_path: {published_path}, 期望哈希: {expected_hash or '未提供'}")

                success = await self._async_download_and_extract_operator(
                    zip_name=zip_name,
                    published_path=published_path,
                    expected_hash=expected_hash,
                    operator_code=operator_code,
                    operator_version=operator_version,
                    target_dir=local_operator_dir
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
                async with self._downloading_lock:
                    self._downloading_operators.discard(operator_code)

    async def _async_download_and_extract_operator(
            self,
            zip_name: str,
            published_path: str,
            expected_hash: Optional[str] = None,
            operator_code: Optional[str] = None,
            operator_version: Optional[str] = None,
            target_dir: Optional[Path] = None
    ) -> bool:
        """下载并解压算子"""
        max_retries = self.config_accessor.get_cache_value('max_retries', 3)
        retry_interval = self.config_accessor.get_cache_value('retry_interval', 1.0)

        # 确定最终解压目录
        if target_dir is None:
            cache_key = self._get_cache_key_from_published_path(published_path)
            extract_dir = self.cache_dir / cache_key
        else:
            extract_dir = target_dir

        # 创建临时目录用于存放下载的 zip 文件
        task_id = id(asyncio.current_task())
        temp_suffix = f"_temp_{task_id}_{int(time.time() * 1000)}"
        temp_cache_key = f"{extract_dir.name}{temp_suffix}"
        temp_dir = self.cache_dir / temp_cache_key
        temp_dir.mkdir(parents=True, exist_ok=True)

        logger.info(
            f"[{extract_dir.name}] 异步下载算子，published_path: {published_path}, 期望哈希: {expected_hash or '未提供'}")

        for attempt in range(1, max_retries + 1):
            logger.info(f"[{extract_dir.name}] 异步下载尝试 {attempt}/{max_retries}")

            try:
                await self._async_safe_delete(temp_dir)
                temp_dir.mkdir(parents=True, exist_ok=True)

                success = await self.minio_client.download_operator(
                    zip_name=zip_name,
                    extract_dir=extract_dir,
                    temp_dir=temp_dir,
                    published_path=published_path
                )

                if success:
                    zip_file_path = temp_dir / zip_name
                    actual_hash = None

                    if zip_file_path.exists():
                        loop = asyncio.get_event_loop()
                        actual_hash = await loop.run_in_executor(
                            None,
                            lambda: HashUtils.calculate_file_md5(zip_file_path)
                        )
                        logger.info(f"[{extract_dir.name}] zip文件实际哈希值: {actual_hash}")

                    if expected_hash and actual_hash:
                        if actual_hash.lower() != expected_hash.lower():
                            logger.error(f"[{extract_dir.name}] zip文件哈希值不匹配: 期望={expected_hash}, 实际={actual_hash}")
                            await self._async_safe_delete(extract_dir)
                            await self._async_safe_delete(temp_dir)
                            continue
                        else:
                            logger.info(f"[{extract_dir.name}] zip文件哈希值验证通过: {actual_hash}")

                    if await self._async_is_valid_operator_dir(extract_dir):
                        if operator_code:
                            hash_to_store = expected_hash or actual_hash
                            await self._async_create_metadata_file(extract_dir, operator_code, operator_version,
                                                                   hash_to_store, published_path)
                        logger.info(f"[{extract_dir.name}] 异步下载并验证成功")
                        return True
                    else:
                        logger.warning(f"[{extract_dir.name}] 解压结果验证失败")
                        await self._async_safe_delete(temp_dir)

            except Exception as e:
                logger.error(f"[{extract_dir.name}] 异步下载尝试 {attempt} 失败: {e}")
                await self._async_safe_delete(temp_dir)

            if attempt < max_retries:
                logger.info(f"[{extract_dir.name}] 等待 {retry_interval} 秒后重试...")
                await asyncio.sleep(retry_interval)

        logger.error(f"[{extract_dir.name}] 达到最大重试次数，下载失败")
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

    async def _async_is_valid_operator_dir(self, operator_dir: Path) -> bool:
        """异步检查算子目录是否有效（必须包含 main.py）"""
        if not operator_dir.exists() or not operator_dir.is_dir():
            return False

        required_file = 'main.py'
        loop = asyncio.get_event_loop()

        main_py_path = operator_dir / required_file
        exists = await loop.run_in_executor(None, main_py_path.exists)

        if exists:
            logger.debug(f"算子目录 {operator_dir} 包含 {required_file}")
            return True

        # 检查子目录
        logger.debug(f"算子目录 {operator_dir} 当前目录缺少 {required_file}，检查子目录...")
        try:
            items = await loop.run_in_executor(None, lambda: list(operator_dir.iterdir()))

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
        """异步调整目录结构：将 source_dir 中的内容移动到 target_dir"""
        try:
            loop = asyncio.get_event_loop()
            items = await loop.run_in_executor(None, lambda: list(source_dir.iterdir()))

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

            await loop.run_in_executor(None, lambda: source_dir.rmdir())
            logger.info(f"目录结构调整完成: 从 {source_dir} 移动到 {target_dir}")

        except Exception as e:
            logger.error(f"调整目录结构失败: {target_dir} <- {source_dir}, error: {e}")
            raise

    async def _async_check_operator_hash(self, operator_dir: Path, expected_hash: str) -> bool:
        """检查算子目录的哈希值是否匹配"""
        try:
            meta_file = operator_dir / '.operator_meta.json'
            if not meta_file.exists():
                logger.warning(f"算子元数据文件不存在: {meta_file}，视为哈希不匹配")
                return False

            loop = asyncio.get_event_loop()
            content = await loop.run_in_executor(
                None,
                lambda: meta_file.read_text(encoding='utf-8')
            )
            meta_data = json.loads(content)

            cached_hash = meta_data.get('package_file_hash', '')
            if not cached_hash:
                logger.warning(f"算子元数据中没有哈希值: {operator_dir}，视为哈希不匹配")
                return False

            logger.info(f"检查算子哈希值 - 缓存哈希={cached_hash}, 期望哈希={expected_hash}")
            return cached_hash.lower() == expected_hash.lower()

        except Exception as e:
            logger.warning(f"检查算子哈希值失败，视为不匹配: {operator_dir}, error: {e}")
            return False

    async def _async_create_metadata_file(self,
                                          operator_dir: Path,
                                          operator_code: str,
                                          operator_version: Optional[str],
                                          package_hash: Optional[str],
                                          published_path: str) -> bool:
        """创建算子元数据文件"""
        try:
            meta_data = {
                'operator_code': operator_code,
                'operator_version': operator_version or 'default',
                'published_path': published_path,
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

    async def cleanup_cache(self):
        """根据配置清理缓存目录（按容量删除最旧算子）"""
        if not self.enable_cache_clean:
            return

        max_size_gb = self.config_accessor.get_cache_value('max_cache_size_gb', 10)
        max_size_bytes = max_size_gb * 1024 ** 3

        items = []
        total_size = 0
        for item in self.cache_dir.iterdir():
            if not item.is_dir():
                continue
            size = 0
            for f in item.glob('**/*'):
                if f.is_file():
                    size += f.stat().st_size
            mtime = item.stat().st_mtime
            items.append((item, size, mtime))
            total_size += size

        if total_size <= max_size_bytes:
            logger.debug(f"缓存大小 {total_size/(1024**3):.2f} GB 未超过阈值 {max_size_gb} GB，无需清理")
            return

        items.sort(key=lambda x: x[2])
        logger.info(f"缓存大小 {total_size/(1024**3):.2f} GB 超过阈值 {max_size_gb} GB，开始清理...")

        deleted_size = 0
        for item, size, mtime in items:
            if total_size - deleted_size <= max_size_bytes:
                break
            await self._async_safe_delete(item)
            deleted_size += size
            logger.info(f"已删除缓存算子: {item.name}, 释放 {size/(1024**2):.2f} MB")

        logger.info(f"缓存清理完成，共释放 {deleted_size/(1024**3):.2f} GB")