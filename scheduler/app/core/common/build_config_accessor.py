# -*- coding: utf-8 -*-

from typing import Any
from .config_manager import ConfigManager


class BuildConfigAccessor:
    """构建配置访问器"""

    _instance = None

    def __new__(cls):
        if cls._instance is None:
            cls._instance = super().__new__(cls)
            cls._instance._config_manager = ConfigManager()
        return cls._instance

    def get_minio_value(self, key: str, default: Any = None) -> Any:
        """获取MinIO配置值"""
        minio_config = self._config_manager.get('minio', {})
        return minio_config.get(key, default)

    def get_operators_whl_path(self) -> str:
        """获取算子Wheel包存储路径"""
        return self.get_minio_value('operators_whl_path', 'operators_whl')

    def get_build_timeout(self) -> int:
        """获取构建超时时间(秒)"""
        return 300