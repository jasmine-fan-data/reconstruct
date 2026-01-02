import os
import yaml
from pathlib import Path
from typing import Dict, Any
from loguru import logger


class ConfigManager:
    _instance = None
    _config = None

    def __new__(cls):
        if cls._instance is None:
            cls._instance = super(ConfigManager, cls).__new__(cls)
            cls._instance._load_config()
        return cls._instance

    def _load_config(self):
        """加载配置文件"""
        config_paths = [
            Path("/app/config/config.yaml"),  # Docker挂载路径
            Path("config/config.yaml"),       # 开发环境路径
            Path(__file__).parent.parent.parent.parent / "config" / "config.yaml"
        ]

        config_file = None
        for path in config_paths:
            if path.exists():
                config_file = path
                break

        if config_file:
            with open(config_file, 'r', encoding='utf-8') as f:
                self._config = yaml.safe_load(f)
            logger.info(f"配置文件加载成功: {config_file}")
        else:
            self._config = {}
            logger.warning("未找到配置文件，使用环境变量和默认值")

        self._apply_env_overrides()

    def _apply_env_overrides(self):
        """应用环境变量覆盖"""
        env_mappings = {
            'MINIO_ENDPOINT': ('minio', 'endpoint'),
            'MINIO_ACCESS_KEY': ('minio', 'access_key'),
            'MINIO_SECRET_KEY': ('minio', 'secret_key'),
            'MINIO_BUCKET_NAME': ('minio', 'bucket_name'),
            'MINIO_OPERATORS_PATH': ('minio', 'operators_path'),
            'MINIO_SECURE': ('minio', 'secure'),
            'CACHE_OPERATORS_DIR': ('cache', 'operators_dir'),
            'CACHE_MAX_RETRIES': ('cache', 'max_retries'),
            'CACHE_RETRY_INTERVAL': ('cache', 'retry_interval'),
            'CACHE_ENABLE_OBS_DOWNLOAD': ('cache', 'enable_obs_download'),
            'MAIN_GENERATE_LOGS': ('logs', 'generate_logs'),
            'MAIN_LOG_DIR': ('logs', 'log_dir'),
        }

        for env_var, config_path in env_mappings.items():
            env_value = os.getenv(env_var)
            if env_value is not None:
                section, key = config_path
                if key == 'secure':
                    env_value = env_value.lower() in ('true', '1', 'yes')
                elif key in ('max_retries',):
                    env_value = int(env_value)
                elif key in ('retry_interval',):
                    env_value = float(env_value)
                elif key == 'enable_obs_download':
                    env_value = env_value.lower() in ('true', '1', 'yes')
                elif key == 'generate_logs':
                    env_value = env_value.lower() in ('true', '1', 'yes')

                if section in self._config and key in self._config[section]:
                    self._config[section][key] = env_value
                    logger.info(f"环境变量覆盖配置: {section}.{key} = {env_value}")

    def get(self, section: str, key: str = None, default=None):
        """获取配置值"""
        if key is None:
            return self._config.get(section, default)
        return self._config.get(section, {}).get(key, default)

    @property
    def minio_config(self) -> Dict[str, Any]:
        return self._config.get('minio', {})

    @property
    def cache_config(self) -> Dict[str, Any]:
        return self._config.get('cache', {})

    @property
    def logs_config(self) -> Dict[str, Any]:
        return self._config.get('logs', {})