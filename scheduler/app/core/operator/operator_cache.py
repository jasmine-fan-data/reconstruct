# -*- coding: utf-8 -*-

import time
import shutil
import threading
import re
from pathlib import Path
from typing import Optional, Dict, Set, Tuple
from loguru import logger

from ..common.config_manager import ConfigManager
from ..common.minio_client import MinioClient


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

    def get_operator_path_by_code(self, operator_code: str, node_published_path: str = None,
                                  operator_version: str = None) -> Optional[Path]:
        """
        根据算子代码和版本获取算子路径

        Args:
            operator_code: 算子代码，如 "query_rewriter", "intent_classifier"
            node_published_path: 节点配置中的发布路径
            operator_version: 算子版本（优先使用）

        Returns:
            算子目录路径，如果获取失败返回None
        """
        if not operator_code:
            logger.error("operator_code 为空")
            return None

        # 添加调试日志
        logger.info(
            f"获取算子路径 - operator_code: {operator_code}, node_published_path: {node_published_path}, operator_version: {operator_version}")

        # 优先使用 operator_version 作为下载路径
        download_path = None
        extracted_version = "default"

        # 优先使用明确的版本号
        if operator_version:
            extracted_version = operator_version
            download_path = f"operators/{operator_code}_{extracted_version.replace('.', '_')}.zip"
            logger.info(f"使用 operator_version 构建下载路径: {download_path}, 版本: {extracted_version}")
        elif node_published_path:
            download_path = node_published_path
            extracted_version = self._extract_version_from_path(download_path)
            logger.info(f"使用 node_published_path 作为下载路径: {download_path}, 提取版本: {extracted_version}")

        # 生成带版本的缓存键
        cache_key = self._get_cache_key(operator_code, extracted_version)
        logger.info(f"生成的缓存键: {cache_key}")

        # 首先尝试在缓存目录中查找
        local_operator_dir = self.cache_dir / cache_key

        if local_operator_dir.exists() and self._is_valid_operator_dir(local_operator_dir):
            logger.info(f"使用本地缓存算子: {cache_key}")
            return local_operator_dir

        # 本地不存在，需要下载
        if not download_path:
            logger.error(f"算子代码 {operator_code} 本地不存在，且未提供下载路径")
            return None

        # 从download_path中提取zip文件名
        zip_name = self._extract_zip_name(download_path)
        logger.info(f"从下载路径 '{download_path}' 中提取zip文件名: '{zip_name}'")

        if not zip_name:
            logger.error(f"无法从下载路径中提取zip文件名: {download_path}")
            return None

        # 获取或创建该算子的下载锁
        with self._lock:
            if operator_code not in self._download_locks:
                self._download_locks[operator_code] = threading.Lock()

        download_lock = self._download_locks[operator_code]

        with download_lock:
            # 双重检查，防止并发时重复下载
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
                    if local_operator_dir.exists() and self._is_valid_operator_dir(local_operator_dir):
                        return local_operator_dir

                self._downloading_operators.add(operator_code)

            try:
                logger.info(f"开始下载算子: {operator_code}, zip: {zip_name}, 路径: {download_path}")
                success = self._download_and_extract_operator(
                    zip_name=zip_name,
                    operator_code=operator_code,
                    version=extracted_version,
                    published_path=download_path
                )

                if success:
                    logger.info(f"算子下载成功: {operator_code}, 版本: {extracted_version}")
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

    def _download_and_extract_operator(self, zip_name: str, operator_code: str,
                                       version: str, published_path: str = None) -> bool:
        """下载并解压算子"""
        max_retries = self.config.cache_config.get('max_retries', 3)
        retry_interval = self.config.cache_config.get('retry_interval', 1.0)

        # 使用带版本的缓存键
        cache_key = self._get_cache_key(operator_code, version)
        extract_dir = self.cache_dir / cache_key
        temp_dir = self.cache_dir / f"{cache_key}_temp"

        # 添加调试日志
        logger.info(f"[{cache_key}] 下载算子，zip_name: {zip_name}, published_path: {published_path}")

        for attempt in range(1, max_retries + 1):
            logger.info(f"[{cache_key}] 下载尝试 {attempt}/{max_retries}")

            try:
                # 清理临时目录
                self._safe_delete(temp_dir)
                self._safe_delete(extract_dir)

                # 从MinIO下载 - 确保传递 published_path
                success = self.minio_client.download_operator(
                    zip_name=zip_name,
                    extract_dir=extract_dir,
                    temp_dir=temp_dir,
                    published_path=published_path  # 确保传递完整的 published_path
                )

                if success:
                    # 确保算子目录是一个有效的Python包
                    self._ensure_operator_package(extract_dir)

                    # 验证解压结果
                    if self._is_valid_operator_dir(extract_dir):
                        logger.info(f"[{cache_key}] 下载并验证成功")
                        return True
                    else:
                        logger.warning(f"[{cache_key}] 解压结果验证失败")

            except Exception as e:
                logger.error(f"[{cache_key}] 下载尝试 {attempt} 失败: {e}")

            # 清理失败的文件
            self._safe_delete(extract_dir)
            self._safe_delete(temp_dir)

            if attempt < max_retries:
                logger.info(f"[{cache_key}] 等待 {retry_interval} 秒后重试...")
                time.sleep(retry_interval)

        logger.error(f"[{cache_key}] 达到最大重试次数，下载失败")
        return False

    def _extract_zip_name(self, published_path: str) -> str:
        """从published_path中提取zip文件名"""
        if not published_path:
            return ""

        # 处理各种路径格式
        if "/" in published_path:
            parts = published_path.split("/")
            return parts[-1]

        return published_path

    def _extract_version_from_path(self, published_path: str) -> str:
        """从published_path中提取版本信息，支持新格式"""
        if not published_path:
            return "default"

        # 匹配新格式：operators/answer_aggregator_1_0_1.zip
        new_pattern = r'(\d+_\d+_\d+)\.zip$'
        match = re.search(new_pattern, published_path)
        if match:
            # 将下划线转换回点号：1_0_1 -> 1.0.1
            return match.group(1).replace('_', '.')

        # 匹配旧格式：operators/intent_classifier/1.0.2.zip
        old_pattern = r'(\d+\.\d+\.\d+)\.zip$'
        match = re.search(old_pattern, published_path)
        if match:
            return match.group(1)

        # 如果没有明确版本，返回"default"
        return "default"

    def _get_cache_key(self, operator_code: str, version: str) -> str:
        """生成缓存键：算子代码_版本（将点号转换为下划线）"""
        if version and version != "default":
            # 清理版本号：1.0.1 -> 1_0_1
            clean_version = version.replace('.', '_')
            return f"{operator_code}_{clean_version}"
        return operator_code

    def _is_valid_operator_dir(self, operator_dir: Path) -> bool:
        """检查算子目录是否有效"""
        if not operator_dir.exists() or not operator_dir.is_dir():
            return False

        required_files = ['main.py', 'operator.yml']
        for file in required_files:
            if not (operator_dir / file).exists():
                logger.debug(f"算子目录 {operator_dir} 缺少文件: {file}")
                return False

        # 验证operator.yml是否可解析
        operator_yml_path = operator_dir / "operator.yml"
        try:
            import yaml
            with open(operator_yml_path, 'r', encoding='utf-8') as f:
                config = yaml.safe_load(f)
                if not config:
                    logger.debug(f"算子目录 {operator_dir} 的 operator.yml 为空")
                    return False
        except Exception as e:
            logger.debug(f"算子目录 {operator_dir} 的 operator.yml 解析失败: {e}")
            return False

        return True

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

    def get_available_operators(self) -> list:
        """获取缓存目录中所有可用的算子"""
        available_operators = []

        if not self.cache_dir.exists():
            return available_operators

        for item in self.cache_dir.iterdir():
            if item.is_dir() and self._is_valid_operator_dir(item):
                # 解析算子代码和版本
                parts = item.name.split('_')

                # 尝试匹配版本号模式（如 query_rewriter_1_0_2）
                version_match = None
                if len(parts) >= 3:
                    # 检查最后一部分是否是版本号（数字_数字_数字）
                    last_part = parts[-1]
                    if re.match(r'^\d+_\d+_\d+$', last_part):
                        version_match = last_part.replace('_', '.')
                        operator_code = '_'.join(parts[:-1])
                    else:
                        # 检查是否有更长的版本号格式
                        potential_version = '_'.join(parts[-3:])
                        if re.match(r'^\d+_\d+_\d+$', potential_version):
                            version_match = potential_version.replace('_', '.')
                            operator_code = '_'.join(parts[:-3])
                        else:
                            operator_code = item.name
                            version_match = "default"
                else:
                    operator_code = item.name
                    version_match = "default"

                # 尝试从operator.yml中读取算子名称
                operator_name = item.name
                operator_yml_path = item / "operator.yml"
                try:
                    import yaml
                    with open(operator_yml_path, 'r', encoding='utf-8') as f:
                        config = yaml.safe_load(f)
                        if config and 'operator_name' in config:
                            operator_name = f"{item.name} ({config['operator_name']}) v{version_match}"
                except Exception:
                    pass

                available_operators.append(operator_name)

        return sorted(available_operators)

    def get_cache_status(self) -> Dict:
        """获取缓存状态"""
        operators = []
        total_size = 0

        if self.cache_dir.exists():
            for op_dir in self.cache_dir.iterdir():
                if op_dir.is_dir():
                    size = sum(f.stat().st_size for f in op_dir.rglob('*') if f.is_file())
                    total_size += size

                    # 解析算子代码和版本
                    parts = op_dir.name.split('_')
                    version_match = "default"
                    operator_code = op_dir.name

                    # 尝试匹配版本号模式
                    if len(parts) >= 3:
                        last_part = parts[-1]
                        if re.match(r'^\d+_\d+_\d+$', last_part):
                            version_match = last_part.replace('_', '.')
                            operator_code = '_'.join(parts[:-1])
                        else:
                            potential_version = '_'.join(parts[-3:])
                            if re.match(r'^\d+_\d+_\d+$', potential_version):
                                version_match = potential_version.replace('_', '.')
                                operator_code = '_'.join(parts[:-3])

                    # 获取算子信息
                    operator_info = {
                        'code': operator_code,
                        'version': version_match,
                        'cache_key': op_dir.name,
                        'size_mb': round(size / 1024 / 1024, 2),
                        'valid': self._is_valid_operator_dir(op_dir)
                    }

                    # 从operator.yml中读取详细信息
                    operator_yml_path = op_dir / "operator.yml"
                    if operator_yml_path.exists():
                        try:
                            import yaml
                            with open(operator_yml_path, 'r', encoding='utf-8') as f:
                                config = yaml.safe_load(f)
                                if config:
                                    operator_info.update({
                                        'name': config.get('operator_name', ''),
                                        'description': config.get('operator_desc', ''),
                                        'operator_version': config.get('operator_version', '')
                                    })
                        except Exception as e:
                            logger.debug(f"读取算子信息失败: {op_dir.name}, error: {e}")

                    operators.append(operator_info)

        return {
            'cache_dir': str(self.cache_dir),
            'total_operators': len(operators),
            'total_size_mb': round(total_size / 1024 / 1024, 2),
            'operators': operators
        }
