# -*- coding: utf-8 -*-

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from contextlib import asynccontextmanager
import multiprocessing
import asyncio

from app.core.common.server_logger import init_file_logging
from app.core.common.unified_logger import LogQueueConsumer
from app.api import execute_graph, execute_operator, health
from app.api.build_operator import router as build_router
from app.core.operator.operator_sandbox import ProcessSandbox
from app.core.common.redis_logger import RedisLogger
from app.core.common.config_accessor import ConfigAccessor
from app.core.operator.operator_cache import OperatorCacheManager

from loguru import logger


async def cache_cleanup_loop():
    """缓存清理循环"""
    config = ConfigAccessor()
    enable_clean = config.get_cache_value('enable_cache_clean', False)
    if not enable_clean:
        return
    interval_hours = config.get_cache_value('cleanup_interval_hours', 24)
    interval_seconds = interval_hours * 3600
    cache_manager = OperatorCacheManager()
    while True:
        try:
            await cache_manager.cleanup_cache()
        except asyncio.CancelledError:
            break
        except Exception as e:
            logger.error(f"缓存清理任务异常: {e}")
        await asyncio.sleep(interval_seconds)


@asynccontextmanager
async def lifespan(app: FastAPI):
    """
    应用生命周期管理
    """
    logger.info("应用启动中...")

    # 初始化文件日志
    init_file_logging()
    logger.info("文件日志已初始化")

    # 创建子进程日志队列
    log_queue = multiprocessing.Queue()
    ProcessSandbox.set_log_queue(log_queue)
    logger.info(f"子进程日志队列已创建: {log_queue}")

    # 启动日志队列消费者
    log_consumer = LogQueueConsumer(log_queue)
    app.state.log_consumer = log_consumer
    logger.info("日志队列消费者已启动")

    # 初始化Redis日志客户端
    redis_logger = RedisLogger()

    # 预热进程池：在服务就绪前提前创建全部工作进程，
    # 避免第一个真实请求承担进程池初始化开销
    try:
        await ProcessSandbox.warmup()
    except Exception as e:
        logger.warning(f"进程池预热失败（不影响服务启动）: {e}")

    # 启动缓存清理任务
    cleanup_task = None
    if ConfigAccessor().get_cache_value('enable_cache_clean', False):
        cleanup_task = asyncio.create_task(cache_cleanup_loop())
        app.state.cleanup_task = cleanup_task
        logger.info("缓存清理后台任务已启动")

    yield

    logger.info("应用关闭中...")
    try:
        log_consumer.stop()
        logger.info("日志队列消费者已停止")
    except Exception as e:
        logger.error(f"停止日志队列消费者时出错: {e}")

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

    # 取消缓存清理任务
    if cleanup_task:
        cleanup_task.cancel()
        try:
            await cleanup_task
        except asyncio.CancelledError:
            pass
        logger.info("缓存清理任务已取消")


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