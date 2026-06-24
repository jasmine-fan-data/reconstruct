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
    enable_file: bool = False, # 本地调试日志输出目录开关
    file_level: int = logging.INFO,
    console_level: int = logging.INFO,
    file_format: str = "%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    console_format: str = "%(levelname)s: %(message)s",
    backup_count: int = 5,
) -> logging.Logger:
    """初始化可复用日志器。"""
    logger = logging.getLogger(name)
    logger.setLevel(min(file_level, console_level) if enable_file else console_level)
    logger.propagate = False

    console_handlers = [
        handler
        for handler in logger.handlers
        if type(handler) is logging.StreamHandler
    ]
    console_handler = console_handlers[0] if console_handlers else logging.StreamHandler(sys.stdout)
    for duplicate in console_handlers[1:]:
        logger.removeHandler(duplicate)
        duplicate.close()
    if not console_handlers:
        logger.addHandler(console_handler)
    elif console_handler.stream is not sys.stdout:
        console_handler.setStream(sys.stdout)
    console_handler.setLevel(console_level)
    console_formatter = logging.Formatter(console_format)
    console_formatter.converter = time_converter
    console_handler.setFormatter(console_formatter)

    log_path = Path(log_dir) if log_dir else DEFAULT_LOG_DIR
    if not log_path.is_absolute():
        log_path = CURRENT_DIR / log_path
    expected_file = (log_path / f"{name}.log").resolve()
    file_handlers = [
        handler
        for handler in logger.handlers
        if isinstance(handler, logging.FileHandler)
    ]
    matching_file_handler = next(
        (
            handler
            for handler in file_handlers
            if enable_file and Path(handler.baseFilename).resolve() == expected_file
        ),
        None,
    )
    for handler in file_handlers:
        if handler is matching_file_handler:
            continue
        logger.removeHandler(handler)
        handler.close()

    if enable_file:
        log_path.mkdir(parents=True, exist_ok=True)
        file_handler = matching_file_handler or TimedRotatingFileHandler(
            filename=expected_file,
            when="W0",
            backupCount=backup_count,
            encoding="utf-8",
        )
        file_handler.setLevel(file_level)
        file_formatter = logging.Formatter(file_format)
        file_formatter.converter = time_converter
        file_handler.setFormatter(file_formatter)
        if matching_file_handler is None:
            logger.addHandler(file_handler)

    return logger

