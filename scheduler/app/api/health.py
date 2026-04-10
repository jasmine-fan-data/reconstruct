# -*- coding: utf-8 -*-

import asyncio
from fastapi import APIRouter
from loguru import logger

from ..core.common.config_accessor import ConfigAccessor
from ..core.common.minio_client import MinioClient
from ..core.common.redis_logger import RedisLogger
from ..core.utils.time_utils import TimeUtils


router = APIRouter(prefix="/health", tags=["health"])

# 健康检查中 OBS 连通性验证的最长等待时间（秒）
_OBS_HEALTH_TIMEOUT = 5.0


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
                is_healthy = await asyncio.wait_for(
                    minio_client.health_check(),
                    timeout=_OBS_HEALTH_TIMEOUT,
                )
                services["obs"] = "connected" if is_healthy else "disconnected"
            except asyncio.TimeoutError:
                logger.error(f"OBS健康检查超时（超过 {_OBS_HEALTH_TIMEOUT}s）")
                services["obs"] = "timeout"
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
        s in ("disconnected", "unknown", "timeout")
        for s in services.values()
    ) else "healthy"

    return {
        "status": status,
        "timestamp": TimeUtils.get_formatted_time_iso(),
        "services": services,
    }
