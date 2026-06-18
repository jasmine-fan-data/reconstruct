"""算子内日志工具。"""

import logging
import sys
from datetime import datetime, timedelta, timezone
from logging.handlers import TimedRotatingFileHandler
from pathlib import Path
from typing import Union


CST = timezone(timedelta(hours=8))
CURRENT_DIR = Path(__file__).resolve().parent
DEFAULT_LOG_DIR = CURRENT_DIR / "logs"


def time_converter(*args):
    """让 logging 使用东八区时间。"""
    return datetime.now(CST).timetuple()


def init_logger(
    name: str = "app",
    log_dir: Union[str, Path, None] = None,
    file_level: int = logging.INFO,
    # console_level: int = logging.WARNING,
    console_level: int = logging.INFO,
    file_format: str = "%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    console_format: str = "%(levelname)s: %(message)s",
    backup_count: int = 5,
) -> logging.Logger:
    """初始化可复用日志器。"""
    log_path = Path(log_dir) if log_dir else DEFAULT_LOG_DIR
    if not log_path.is_absolute():
        log_path = CURRENT_DIR / log_path
    log_path.mkdir(parents=True, exist_ok=True)

    logger = logging.getLogger(name)
    logger.setLevel(min(file_level, console_level))
    if logger.handlers:
        return logger

    file_handler = TimedRotatingFileHandler(
        filename=log_path / f"{name}.log",
        when="W0",
        backupCount=backup_count,
        encoding="utf-8",
    )
    file_handler.setLevel(file_level)
    file_formatter = logging.Formatter(file_format)
    file_formatter.converter = time_converter
    file_handler.setFormatter(file_formatter)

    console_handler = logging.StreamHandler(sys.stdout)
    console_handler.setLevel(console_level)
    console_formatter = logging.Formatter(console_format)
    console_formatter.converter = time_converter
    console_handler.setFormatter(console_formatter)

    logger.addHandler(file_handler)
    logger.addHandler(console_handler)
    return logger

