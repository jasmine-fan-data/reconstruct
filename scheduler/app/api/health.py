# -*- coding: utf-8 -*-

from fastapi import APIRouter
from datetime import datetime
from typing import Dict
from loguru import logger

from ..core.common.config_accessor import ConfigAccessor
from ..core.common.minio_client import MinioClient

router = APIRouter(prefix="/health", tags=["health"])


@router.get("")
async def health_check():
    """
    健康检查端点
    检查以下服务的连接状态：
    - 自身服务
    - OBS(仅当cache.enable_obs_download开启时检查)
    """
    services: Dict[str, str] = {
        "self": "healthy"
    }

    # 检查OBS
    try:
        config_accessor = ConfigAccessor()
        enable_obs_download = config_accessor.is_feature_enabled('obs_download')

        if enable_obs_download:
            logger.info("OBS下载已启用，执行OBS健康检查")
            minio_client = MinioClient()
            # 异步健康检查
            is_healthy = await minio_client.health_check()
            services["obs"] = "connected" if is_healthy else "disconnected"

            # 获取调试信息
            client_info = minio_client.get_client_info()
            logger.info(f"OBS健康检查结果: {'connected' if is_healthy else 'disconnected'}")
            logger.debug(f"OBS客户端配置: {client_info}")
        else:
            services["obs"] = "disabled"
            logger.info("OBS下载已禁用，跳过OBS健康检查")

    except Exception as e:
        logger.error(f"OBS健康检查失败: {e}")
        services["obs"] = "disconnected"

    # 判断整体状态
    unhealthy_services = [
        service for service, status in services.items()
        if status == "disconnected"
    ]

    if unhealthy_services:
        status = "unhealthy"
        logger.warning(f"以下服务不健康: {unhealthy_services}")
    else:
        status = "healthy"

    return {
        "status": status,
        "service": "langgraph-flow-executor",
        "timestamp": datetime.now().isoformat(),
        "services": services
    }