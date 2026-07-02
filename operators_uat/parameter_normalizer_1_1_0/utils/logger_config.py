import sys
import time
from functools import wraps

from log import logger


def log_execution_time(func):
    """
    装饰器，用于记录函数的运行时间并将其记录到日志中。
    """

    def wrapper(*args, **kwargs):
        start_time = time.time()
        result = func(*args, **kwargs)
        end_time = time.time()
        elapsed_time = end_time - start_time
        wrapper.elapsed_time = elapsed_time
        logger.info(f'Function "{func.__name__}" took {elapsed_time:.4f} seconds to run.')
        return result

    return wrapper


def log_generator_execution_time(func):
    """
    装饰器，用于记录生成器函数生成所有项的总时间。
    """

    @wraps(func)
    def wrapper(*args, **kwargs):
        start_time = time.time()
        generator = func(*args, **kwargs)
        try:
            while True:
                yield next(generator)
        except StopIteration:
            end_time = time.time()
            elapsed_time = end_time - start_time
            wrapper.elapsed_time = elapsed_time
            logger.info(f'Function "{func.__name__}" took {elapsed_time:.4f} seconds to run.')

    return wrapper


def configure_logger(filename, prefix=""):
    """配置 Loguru logger."""
    logger.remove()  # 移除默认配置

    # 定义日志格式，包含日志前缀
    log_format = (
        "<green>{time:YYYY-MM-DD HH:mm:ss.SSS}</green> | "
        "<level>{level: <8}</level> | "
        "<cyan>{name}</cyan>:<cyan>{function}</cyan>:<cyan>{line}</cyan> | "
        "<level>{message}</level>"
    )
    logger.add(sys.stdout, format=log_format)
    logger.add(filename, rotation='10 MB', format=log_format, retention='1 month')

    if prefix:
        logger.bind(id=prefix)
