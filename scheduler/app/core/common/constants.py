# -*- coding: utf-8 -*-

from enum import Enum


class NodeStatus(str, Enum):
    """节点状态"""
    SUCCESS = "success"
    FAIL = "fail"
    SKIPPED = "skipped"
    RISK = "risk"


class ExecutionStatus(str, Enum):
    """执行状态"""
    SUCCESS = "success"
    FAIL = "fail"
    RISK = "risk"


class OperatorPathFormat(str, Enum):
    """算子路径格式"""
    FLAT = "flat"
    VERSIONED = "versioned"


class LogLevel(str, Enum):
    """日志级别"""
    DEBUG = "debug"
    INFO = "info"
    WARNING = "warning"
    ERROR = "error"
    CRITICAL = "critical"


class CacheStatus(str, Enum):
    """缓存状态"""
    HIT = "hit"
    MISS = "miss"
    DOWNLOADING = "downloading"
    ERROR = "error"


class NodeRouteStatus(str, Enum):
    """节点路由状态"""
    CONTINUE = "continue"
    END = "end"
    CONDITION_MET = "condition_met"
    CONDITION_NOT_MET = "condition_not_met"