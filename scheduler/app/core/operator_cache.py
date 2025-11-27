import time
import shutil
import threading
from pathlib import Path
from typing import Optional, Dict, Set
from loguru import logger

from .config_manager import ConfigManager
from .minio_client import MinioClient


class OperatorCacheManager:
    _instance = None
    _lock = threading.Lock()
    _download_locks: Dict[str, threading.Lock] = {}  # 每个算子的下载锁

    def __new__(cls):
        if cls._instance is None:
            with cls._lock:
                if cls._instance is None:
                    cls._instance = super(OperatorCacheManager, cls).__new__(cls)
                    cls._instance._initialize()
        return cls._instance

    def _initialize(self):
        """初始化缓存管理器"""
        self.config = ConfigManager()
        self.minio_client = MinioClient()

        # 创建缓存目录 - 使用相对路径
        cache_dir_config = self.config.cache_config.get('operators_dir', './operators_cache')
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

        self.cache_dir.mkdir(parents=True, exist_ok=True)

        # 正在下载的算子集合
        self._downloading_operators: Set[str] = set()
        self._downloading_lock = threading.Lock()

        logger.info(f"算子缓存管理器初始化完成，缓存目录: {self.cache_dir}")

    def get_operator_path(self, operator_name: str) -> Optional[Path]:
        """
        获取算子路径，如果本地不存在则从MinIO下载

        Args:
            operator_name: 算子名称，如 "query_rewriter"

        Returns:
            算子目录路径，如果获取失败返回None
        """
        operator_zip_name = f"{operator_name}.zip"
        local_operator_dir = self.cache_dir / operator_name

        # 检查本地是否已存在
        if local_operator_dir.exists() and self._is_valid_operator_dir(local_operator_dir):
            logger.info(f"使用本地缓存算子: {operator_name}")
            return local_operator_dir

        # 获取或创建该算子的下载锁
        with self._lock:
            if operator_name not in self._download_locks:
                self._download_locks[operator_name] = threading.Lock()

        download_lock = self._download_locks[operator_name]

        with download_lock:
            # 双重检查，防止并发时重复下载
            if local_operator_dir.exists() and self._is_valid_operator_dir(local_operator_dir):
                logger.info(f"并发下载后使用本地缓存算子: {operator_name}")
                return local_operator_dir

            # 标记为正在下载
            with self._downloading_lock:
                if operator_name in self._downloading_operators:
                    logger.warning(f"算子 {operator_name} 正在被其他线程下载，等待...")
                    # 等待其他线程下载完成
                    while operator_name in self._downloading_operators:
                        time.sleep(0.1)
                    # 再次检查是否下载完成
                    if local_operator_dir.exists() and self._is_valid_operator_dir(local_operator_dir):
                        return local_operator_dir

                self._downloading_operators.add(operator_name)

            try:
                logger.info(f"开始下载算子: {operator_name}")
                success = self._download_and_extract_operator(operator_zip_name, operator_name)

                if success:
                    logger.info(f"算子下载成功: {operator_name}")
                    return local_operator_dir
                else:
                    logger.error(f"算子下载失败: {operator_name}")
                    return None

            except Exception as e:
                logger.error(f"算子下载过程中发生异常: {operator_name}, error: {e}")
                return None
            finally:
                # 移除下载标记
                with self._downloading_lock:
                    self._downloading_operators.discard(operator_name)

    def get_operator_path_by_name(self, operator_name: str, zip_name: str, published_path: str = None) -> Optional[
        Path]:
        """
        根据算子名称和ZIP文件名获取算子路径

        Args:
            operator_name: 算子名称，如 "9ad84edda20f7205fe0f44cabced68f9"
            zip_name: ZIP文件名，如 "9ad84edda20f7205fe0f44cabced68f9.zip"
            published_path: 完整的发布路径，如 "operators/9ad84edda20f7205fe0f44cabced68f9.zip"

        Returns:
            算子目录路径，如果获取失败返回None
        """
        # 直接使用传入的 published_path，不进行额外拼接
        if published_path:
            logger.info(f"使用完整发布路径: {published_path}")

        local_operator_dir = self.cache_dir / operator_name

        # 检查本地是否已存在
        if local_operator_dir.exists() and self._is_valid_operator_dir(local_operator_dir):
            logger.info(f"使用本地缓存算子: {operator_name}")
            return local_operator_dir

        # 获取或创建该算子的下载锁
        with self._lock:
            if operator_name not in self._download_locks:
                self._download_locks[operator_name] = threading.Lock()

        download_lock = self._download_locks[operator_name]

        with download_lock:
            # 双重检查，防止并发时重复下载
            if local_operator_dir.exists() and self._is_valid_operator_dir(local_operator_dir):
                logger.info(f"并发下载后使用本地缓存算子: {operator_name}")
                return local_operator_dir

            # 标记为正在下载
            with self._downloading_lock:
                if operator_name in self._downloading_operators:
                    logger.warning(f"算子 {operator_name} 正在被其他线程下载，等待...")
                    # 等待其他线程下载完成
                    while operator_name in self._downloading_operators:
                        time.sleep(0.1)
                    # 再次检查是否下载完成
                    if local_operator_dir.exists() and self._is_valid_operator_dir(local_operator_dir):
                        return local_operator_dir

                self._downloading_operators.add(operator_name)

            try:
                logger.info(f"开始下载算子: {operator_name}")
                success = self._download_and_extract_operator(zip_name, operator_name, published_path)

                if success:
                    logger.info(f"算子下载成功: {operator_name}")
                    return local_operator_dir
                else:
                    logger.error(f"算子下载失败: {operator_name}")
                    return None

            except Exception as e:
                logger.error(f"算子下载过程中发生异常: {operator_name}, error: {e}")
                return None
            finally:
                # 移除下载标记
                with self._downloading_lock:
                    self._downloading_operators.discard(operator_name)

    def _is_valid_operator_dir(self, operator_dir: Path) -> bool:
        """检查算子目录是否有效"""
        required_files = ['main.py', 'operator.yml']
        return all((operator_dir / file).exists() for file in required_files)

    def _download_and_extract_operator(self, zip_name: str, operator_name: str, published_path: str = None) -> bool:
        """下载并解压算子"""
        max_retries = self.config.cache_config.get('max_retries', 3)
        retry_interval = self.config.cache_config.get('retry_interval', 1.0)

        extract_dir = self.cache_dir / operator_name
        temp_dir = self.cache_dir / f"{operator_name}_temp"

        for attempt in range(1, max_retries + 1):
            logger.info(f"[{operator_name}] 下载尝试 {attempt}/{max_retries}")

            try:
                # 清理临时目录
                self._safe_delete(temp_dir)
                self._safe_delete(extract_dir)

                # 从MinIO下载
                success = self.minio_client.download_operator(
                    zip_name=zip_name,
                    extract_dir=extract_dir,
                    temp_dir=temp_dir,
                    published_path=published_path
                )

                if success:
                    # 确保算子目录是一个有效的Python包
                    self._ensure_operator_package(extract_dir)

                    # 验证解压结果
                    if self._is_valid_operator_dir(extract_dir):
                        logger.info(f"[{operator_name}] 下载并验证成功")
                        return True
                    else:
                        logger.warning(f"[{operator_name}] 解压结果验证失败")

            except Exception as e:
                logger.error(f"[{operator_name}] 下载尝试 {attempt} 失败: {e}")

            # 清理失败的文件
            self._safe_delete(extract_dir)
            self._safe_delete(temp_dir)

            if attempt < max_retries:
                logger.info(f"[{operator_name}] 等待 {retry_interval} 秒后重试...")
                time.sleep(retry_interval)

        logger.error(f"[{operator_name}] 达到最大重试次数，下载失败")
        return False

    def _ensure_operator_package(self, operator_dir: Path):
        """确保算子目录是一个有效的Python包"""
        init_file = operator_dir / "__init__.py"
        if not init_file.exists():
            # 创建空的 __init__.py 文件
            init_file.write_text("# Auto-generated init file\n", encoding='utf-8')
            logger.debug(f"创建 __init__.py 文件: {init_file}")

    def _safe_delete(self, path: Path):
        """安全删除文件或目录"""
        if path.exists():
            try:
                if path.is_file():
                    path.unlink()
                else:
                    shutil.rmtree(path)
                logger.debug(f"已删除: {path}")
            except Exception as e:
                logger.warning(f"删除失败: {path}, error: {e}")

    def get_cache_status(self) -> Dict:
        """获取缓存状态"""
        operators = []
        total_size = 0

        for op_dir in self.cache_dir.iterdir():
            if op_dir.is_dir():
                size = sum(f.stat().st_size for f in op_dir.rglob('*') if f.is_file())
                total_size += size
                operators.append({
                    'name': op_dir.name,
                    'size_mb': round(size / 1024 / 1024, 2),
                    'valid': self._is_valid_operator_dir(op_dir)
                })

        return {
            'cache_dir': str(self.cache_dir),
            'total_operators': len(operators),
            'total_size_mb': round(total_size / 1024 / 1024, 2),
            'operators': operators
        }