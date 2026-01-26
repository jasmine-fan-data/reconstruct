# -*- coding: utf-8 -*-

from pathlib import Path
from typing import Union, Optional
from loguru import logger


class PathUtils:
    """路径工具类"""

    @staticmethod
    def parse_cache_key(operator_code: str, operator_version: Optional[str] = None) -> str:
        """生成缓存键"""
        if operator_version:
            clean_version = operator_version.replace('.', '_')
            return f"{operator_code}_{clean_version}"
        return operator_code

    @staticmethod
    def build_zip_name(operator_code: str, operator_version: Optional[str] = None) -> str:
        """构建zip文件名"""
        if operator_version:
            return f"{operator_code}_{operator_version.replace('.', '_')}.zip"
        return f"{operator_code}.zip"

    @staticmethod
    def normalize_path(path: Union[str, Path], base_dir: Optional[Path] = None) -> Path:
        """规范化路径"""
        if isinstance(path, str):
            path = Path(path)

        if not path.is_absolute() and base_dir:
            path = base_dir / path

        return path.resolve()

    @staticmethod
    def safe_delete(path: Path) -> bool:
        """安全删除文件或目录"""
        if not path.exists():
            return True

        try:
            if path.is_file():
                path.unlink()
            else:
                import shutil
                shutil.rmtree(path)
            logger.debug(f"已删除: {path}")
            return True
        except Exception as e:
            logger.warning(f"删除失败: {path}, error: {e}")
            return False