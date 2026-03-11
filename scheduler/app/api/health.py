# -*- coding: utf-8 -*-

from fastapi import APIRouter
from loguru import logger

from ..core.common.config_accessor import ConfigAccessor
from ..core.common.minio_client import MinioClient
from ..core.common.redis_logger import RedisLogger
from ..core.utils.time_utils import TimeUtils


router = APIRouter(prefix="/health", tags=["health"])


@router.get("")
async def health_check():
    """
    健康检查端点
    检查Redis和OBS（仅在配置启用时检查）
    """
    services = {"self": "healthy"}

    try:
        config_accessor = ConfigAccessor()

        # 检查Redis
        # redis_config = config_accessor.get('redis_logs', {})
        # if redis_config.get('enable_stdout_logs', False):
        #     try:
        #         redis_logger = RedisLogger()
        #         if redis_logger.enabled:
        #             client = redis_logger._client
        #             client.ping()
        #             services["redis"] = "connected"
        #         else:
        #             services["redis"] = "disabled"
        #     except Exception as e:
        #         logger.error(f"Redis检查失败: {e}")
        #         services["redis"] = "disconnected"
        # else:
        #     services["redis"] = "disabled"

        # 检查OBS
        if config_accessor.is_feature_enabled('obs_download'):
            try:
                minio_client = MinioClient()
                is_healthy = await minio_client.health_check()
                services["obs"] = "connected" if is_healthy else "disconnected"
            except Exception as e:
                logger.error(f"OBS检查失败: {e}")
                services["obs"] = "disconnected"
        else:
            services["obs"] = "disabled"

    except Exception as e:
        logger.error(f"健康检查异常: {e}")
        services["redis"] = "unknown"
        services["obs"] = "unknown"

    # 判断整体状态
    status = "unhealthy" if any(
        s == "disconnected" or s == "unknown"
        for s in services.values()
    ) else "healthy"

    return {
        "status": status,
        "timestamp": TimeUtils.get_formatted_time_iso(),
        "services": services
    }