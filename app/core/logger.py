import sys
from loguru import logger
from app.config import get_settings


def setup_logger():
    settings = get_settings()
    logger.remove()
    logger.add(
        sys.stdout,
        level=settings.log_level,
        format="{time:YYYY-MM-DD HH:mm:ss.SSS} | {level} | {message}",
        backtrace=True,
        diagnose=False,
    )


setup_logger()
