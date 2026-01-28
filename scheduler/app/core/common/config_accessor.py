# -*- coding: utf-8 -*-

from typing import Any, Dict
from loguru import logger

from .config_manager import ConfigManager


class ConfigAccessor:
    """统一配置访问器"""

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
    def cache(self) -> Dict[str, Any]:
        """获取缓存配置"""
        return self._get_section('cache')

    @property
    def logs(self) -> Dict[str, Any]:
        """获取日志配置"""
        return self._get_section('logs')

    @property
    def process_pool(self) -> Dict[str, Any]:
        """获取进程池配置"""
        return self._get_section('process_pool')

    @property
    def node_defaults(self) -> Dict[str, Any]:
        """获取节点默认配置"""
        return self._get_section('node_defaults')

    def get_node_defaults_value(self, key: str, default: Any = None) -> Any:
        """获取节点默认配置值"""
        return self.node_defaults.get(key, default)

    def get(self, section: str, default: Any = None) -> Any:
        """获取配置节"""
        return self._get_section(section) or default

    def _get_section(self, section: str) -> Dict[str, Any]:
        """获取配置节"""
        config = self._config_manager.get(section, default={})
        if not config:
            logger.warning(f"配置节 '{section}' 为空或不存在")
        return config

    def get_minio_value(self, key: str, default: Any = None) -> Any:
        """获取MinIO配置值"""
        return self.minio.get(key, default)

    def get_cache_value(self, key: str, default: Any = None) -> Any:
        """获取缓存配置值"""
        return self.cache.get(key, default)

    def get_logs_value(self, key: str, default: Any = None) -> Any:
        """获取日志配置值"""
        return self.logs.get(key, default)

    def get_process_pool_value(self, key: str, default: Any = None) -> Any:
        """获取进程池配置值"""
        return self.process_pool.get(key, default)

    def is_feature_enabled(self, feature: str) -> bool:
        """检查功能是否启用"""
        feature_map = {
            'obs_download': self.get_cache_value('enable_obs_download', True),
            'generate_logs': self.get_logs_value('generate_logs', True)
        }
        return feature_map.get(feature, False)