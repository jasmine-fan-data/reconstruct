# -*- coding: utf-8 -*-

import time
import uuid
from datetime import datetime
from pathlib import Path
from typing import Dict, Any, Optional, Union
from types import SimpleNamespace
import json
from loguru import logger


def gen_run_id():
    return f"run-{int(time.time()*1000)}-{uuid.uuid4().hex[:8]}"


def gen_trace_id(existing_trace_id=None):
    """优先使用传入的trace_id，如果没有则生成新的"""
    if existing_trace_id and existing_trace_id.strip():
        return existing_trace_id.strip()
    return f"trace-{uuid.uuid4().hex[:8]}"


def get_formatted_time() -> str:
    """获取格式化的时间字符串"""
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def get_timestamp() -> float:
    """获取当前时间戳"""
    return time.time()


def calculate_latency_ms(start_timestamp: float, end_timestamp: float) -> int:
    """计算耗时（毫秒）"""
    return int((end_timestamp - start_timestamp) * 1000)


def dict_to_simplenamespace(d: Dict) -> SimpleNamespace:
    """
    把 dict 转成支持点号访问的对象

    Args:
        d: 要转换的字典

    Returns:
        SimpleNamespace对象
    """
    if not isinstance(d, dict):
        return d
    return SimpleNamespace(**{k: dict_to_simplenamespace(v) for k, v in d.items()})


def safe_getattr(obj: Any, attr_path: str, default=None) -> Any:
    """
    安全地获取嵌套属性，支持点号路径

    Args:
        obj: 要获取属性的对象
        attr_path: 属性路径，如 "data.intent_label"
        default: 默认值

    Returns:
        属性值或默认值
    """
    if not attr_path:
        return default

    parts = attr_path.split('.')
    current = obj

    for part in parts:
        if hasattr(current, part):
            current = getattr(current, part)
        elif isinstance(current, dict) and part in current:
            current = current[part]
        else:
            return default

    return current


def parse_cache_key(operator_code: str, operator_version: Optional[str] = None) -> str:
    """
    生成缓存键

    Args:
        operator_code: 算子代码
        operator_version: 算子版本

    Returns:
        缓存键字符串
    """
    if operator_version:
        clean_version = operator_version.replace('.', '_')
        return f"{operator_code}_{clean_version}"
    return operator_code


def build_zip_name(operator_code: str, operator_version: Optional[str] = None) -> str:
    """
    构建zip文件名

    Args:
        operator_code: 算子代码
        operator_version: 算子版本

    Returns:
        zip文件名
    """
    if operator_version:
        return f"{operator_code}_{operator_version.replace('.', '_')}.zip"
    return f"{operator_code}.zip"


def normalize_path(path: Union[str, Path], base_dir: Optional[Path] = None) -> Path:
    """
    规范化路径

    Args:
        path: 原始路径
        base_dir: 基础目录

    Returns:
        规范化的Path对象
    """
    if isinstance(path, str):
        path = Path(path)

    if not path.is_absolute() and base_dir:
        path = base_dir / path

    return path.resolve()


def safe_json_dumps(data: Any, ensure_ascii: bool = False, indent: int = 2) -> str:
    """
    安全的JSON序列化，处理非JSON序列化对象

    Args:
        data: 要序列化的数据
        ensure_ascii: 是否确保ASCII
        indent: 缩进

    Returns:
        JSON字符串
    """

    def default_serializer(obj):
        if hasattr(obj, '__dict__'):
            return obj.__dict__
        elif hasattr(obj, 'dict'):
            return obj.dict()
        else:
            return str(obj)

    return json.dumps(data, ensure_ascii=ensure_ascii, indent=indent, default=default_serializer)


def parse_endpoint_url(endpoint: str) -> tuple:
    """
    解析端点URL

    Args:
        endpoint: 端点URL

    Returns:
        (clean_endpoint, bucket_name) 元组
    """
    import re
    from urllib.parse import urlparse

    original_endpoint = endpoint

    if not endpoint.startswith(('http://', 'https://')):
        endpoint = f'http://{endpoint}'

    try:
        parsed = urlparse(endpoint)
        clean_endpoint = parsed.netloc

        if parsed.port:
            clean_endpoint = f"{parsed.hostname}:{parsed.port}"
        else:
            clean_endpoint = parsed.hostname

        bucket_from_path = None
        if parsed.path and parsed.path != '/':
            path_parts = parsed.path.strip('/').split('/')
            if path_parts:
                bucket_candidate = path_parts[0]
                if re.match(r'^[a-z0-9][a-z0-9\.\-]{1,61}[a-z0-9]$', bucket_candidate):
                    bucket_from_path = bucket_candidate
                    logger.debug(f"从端点路径中发现存储桶名: {bucket_from_path}")

        return clean_endpoint, bucket_from_path

    except Exception as e:
        logger.warning(f"解析端点URL失败 {original_endpoint}: {e}")
        return original_endpoint, None


class ExecutionTimer:
    """执行计时器"""

    def __init__(self):
        self.start_time = None
        self.end_time = None
        self.start_timestamp = None
        self.end_timestamp = None

    def start(self):
        """开始计时"""
        self.start_time = get_formatted_time()
        self.start_timestamp = get_timestamp()
        return self.start_time

    def end(self):
        """结束计时"""
        self.end_time = get_formatted_time()
        self.end_timestamp = get_timestamp()
        return self.end_time

    def get_latency_ms(self) -> int:
        """获取耗时（毫秒）"""
        if self.start_timestamp and self.end_timestamp:
            return calculate_latency_ms(self.start_timestamp, self.end_timestamp)
        return 0

    def get_formatted_duration(self) -> str:
        """获取格式化的持续时间"""
        latency_ms = self.get_latency_ms()
        seconds = latency_ms / 1000
        if seconds < 60:
            return f"{seconds:.2f}s"
        else:
            minutes = seconds // 60
            remaining_seconds = seconds % 60
            return f"{int(minutes)}m {remaining_seconds:.2f}s"