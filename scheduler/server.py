# -*- coding: utf-8 -*-

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from contextlib import asynccontextmanager

from app.core.common.server_logger import init_file_logging
from app.api import execute_graph, execute_operator, health
from app.api.build_operator import router as build_router
from app.core.operator.operator_sandbox import ProcessSandbox
from app.core.common.redis_logger import RedisLogger

from loguru import logger


@asynccontextmanager
async def lifespan(app: FastAPI):
    """
    应用生命周期管理
    """
    logger.info("应用启动中...")

    # 初始化文件日志（仅在server服务中生效）
    init_file_logging()
    logger.info("文件日志已初始化")

    # 初始化Redis日志客户端
    redis_logger = RedisLogger()

    yield

    logger.info("应用关闭中...")
    try:
        await ProcessSandbox.shutdown()
        logger.info("进程池已关闭")
    except Exception as e:
        logger.error(f"关闭进程池时出错: {e}")

    # 关闭Redis日志客户端
    try:
        redis_logger.shutdown()
        logger.info("Redis日志客户端已关闭")
    except Exception as e:
        logger.error(f"关闭Redis日志客户端时出错: {e}")


def create_app():
    app = FastAPI(lifespan=lifespan)

    # 添加CORS中间件
    app.add_middleware(
        CORSMiddleware,
        allow_origins=["*"],
        allow_methods=["*"],
        allow_headers=["*"],
    )

    # 注册路由
    app.include_router(execute_graph.router)
    app.include_router(execute_operator.router)
    app.include_router(health.router)
    app.include_router(build_router)

    return app


app = create_app()