# -*- coding: utf-8 -*-

from typing import Any, Dict
from loguru import logger

from .config_manager import ConfigManager


class BuildConfigAccessor:
    """构建配置访问器"""

    _instance = None
    _config_manager = None

    def __new__(cls):
        if cls._instance is None:
            cls._instance = super().__new__(cls)
            cls._instance._config_manager = ConfigManager()
        return cls._instance

    @property
    def minio(self) -> Dict[str, Any]:
        """获取MinIO配置"""
        return self._get_section('minio')

    @property
    def build(self) -> Dict[str, Any]:
        """获取构建配置"""
        return self._get_section('build', default={})

    def get_minio_value(self, key: str, default: Any = None) -> Any:
        """获取MinIO配置值"""
        return self.minio.get(key, default)

    def get_build_value(self, key: str, default: Any = None) -> Any:
        """获取构建配置值"""
        return self.build.get(key, default)

    def get_operators_whl_path(self) -> str:
        """获取算子Wheel包存储路径"""
        return self.get_minio_value('operators_whl_path', 'operators_whl')

    def get_build_temp_dir(self) -> str:
        """获取构建临时目录"""
        return self.get_build_value('temp_dir', './build_temp')

    def get_build_timeout(self) -> int:
        """获取构建超时时间(秒)"""
        return self.get_build_value('timeout_seconds', 300)

    def _get_section(self, section: str, default: Any = None) -> Dict[str, Any]:
        """获取配置节"""
        config = self._config_manager.get(section, default={})
        if not config:
            logger.debug(f"配置节 '{section}' 为空或不存在")
        return config