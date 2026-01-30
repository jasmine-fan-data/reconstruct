# -*- coding: utf-8 -*-

import time
import uuid
from datetime import datetime, timezone, timedelta


class TimeUtils:
    """时间工具类"""

    # 北京时区 (UTC+8)
    BEIJING_TZ = timezone(timedelta(hours=8))

    @staticmethod
    def gen_run_id() -> str:
        """生成运行ID"""
        return f"run-{int(time.time() * 1000)}-{uuid.uuid4().hex[:8]}"

    @staticmethod
    def gen_trace_id(existing_trace_id: str = None) -> str:
        """生成跟踪ID"""
        if existing_trace_id and existing_trace_id.strip():
            return existing_trace_id.strip()
        return f"trace-{uuid.uuid4().hex[:8]}"

    @staticmethod
    def get_formatted_time() -> str:
        """获取格式化的时间字符串（北京时间）"""
        # 使用北京时区
        return datetime.now(TimeUtils.BEIJING_TZ).strftime("%Y-%m-%d %H:%M:%S")

    @staticmethod
    def get_formatted_time_iso() -> str:
        """获取ISO格式的时间字符串（北京时间）"""
        return datetime.now(TimeUtils.BEIJING_TZ).isoformat()

    @staticmethod
    def get_timestamp() -> float:
        """获取当前时间戳（UTC时间，与时区无关）"""
        return time.time()

    @staticmethod
    def calculate_latency_ms(start_timestamp: float, end_timestamp: float) -> int:
        """计算耗时（毫秒）"""
        return int((end_timestamp - start_timestamp) * 1000)

    @staticmethod
    def format_duration(seconds: float) -> str:
        """格式化持续时间"""
        if seconds < 60:
            return f"{seconds:.2f}s"
        else:
            minutes = seconds // 60
            remaining_seconds = seconds % 60
            return f"{int(minutes)}m {remaining_seconds:.2f}s"

    @staticmethod
    def get_beijing_datetime() -> datetime:
        """获取当前北京时间的datetime对象"""
        return datetime.now(TimeUtils.BEIJING_TZ)


class ExecutionTimer:
    """执行计时器"""

    def __init__(self):
        self.start_time = None
        self.end_time = None
        self.start_timestamp = None
        self.end_timestamp = None

    def start(self):
        """开始计时"""
        self.start_time = TimeUtils.get_formatted_time()
        self.start_timestamp = TimeUtils.get_timestamp()
        return self.start_time

    def end(self):
        """结束计时"""
        self.end_time = TimeUtils.get_formatted_time()
        self.end_timestamp = TimeUtils.get_timestamp()
        return self.end_time

    def get_latency_ms(self) -> int:
        """获取耗时（毫秒）"""
        if self.start_timestamp and self.end_timestamp:
            return TimeUtils.calculate_latency_ms(self.start_timestamp, self.end_timestamp)
        return 0

    def get_formatted_duration(self) -> str:
        """获取格式化的持续时间"""
        latency_ms = self.get_latency_ms()
        seconds = latency_ms / 1000
        return TimeUtils.format_duration(seconds)