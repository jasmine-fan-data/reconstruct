# -*- coding: utf-8 -*-

import sys
import threading
import time
import traceback
from contextvars import ContextVar
from contextlib import contextmanager
from typing import Dict, Any
from loguru import logger
import inspect

from .redis_logger import RedisLogger
from .config_accessor import ConfigAccessor
from ..utils.time_utils import TimeUtils

current_trace_id: ContextVar[str] = ContextVar('trace_id', default='')
current_execution_id: ContextVar[str] = ContextVar('execution_id', default='')


class UnifiedLogger:
    """统一日志管理器，支持stdout实时日志记录到Redis"""

    _instance = None
    _lock = threading.Lock()

    def __new__(cls):
        if cls._instance is None:
            with cls._lock:
                if cls._instance is None:
                    cls._instance = super().__new__(cls)
                    cls._instance._initialize()
        return cls._instance

    def _initialize(self):
        """初始化日志系统"""
        self.config_accessor = ConfigAccessor()
        redis_config = self.config_accessor.get('redis_logs', {})
        self.redis_enabled = redis_config.get('enabled', False)

        # 初始化Redis客户端
        self.redis_logger = RedisLogger() if self.redis_enabled else None

        # 设置loguru处理器
        self._setup_loguru_handler()

        logger.info(f"统一日志管理器初始化完成，Redis日志: {'已启用' if self.redis_enabled else '已禁用'}")

    def _setup_loguru_handler(self):
        """设置loguru处理器，将stdout日志发送到Redis"""
        if not self.redis_enabled:
            return

        def redis_sink(message):
            """自定义loguru sink，将日志发送到Redis"""
            try:
                trace_id = current_trace_id.get()

                if not trace_id or trace_id == '':
                    return

                # 获取执行ID
                execution_id = current_execution_id.get()

                # 构建日志条目
                log_entry = {
                    "log_id": f"{int(time.time() * 1000)}",
                    "timestamp": time.strftime("%Y-%m-%dT%H:%M:%S", time.gmtime()),
                    "level": message.record["level"].name,
                    "service": self.redis_logger.service_name,
                    "host": self.redis_logger.host_name,
                    "trace_id": trace_id,
                    "execution_id": execution_id,
                    "logger": message.record["name"],
                    "message": message.record["message"],
                    "source": "stdout",
                    "pid": threading.get_ident(),
                }

                # 添加异常堆栈信息
                if message.record.get("exception"):
                    log_entry["stack_trace"] = "".join(
                        traceback.format_exception(*message.record["exception"])
                    )

                # 发送到Redis
                self.redis_logger.log(
                    trace_id=trace_id,
                    level=message.record["level"].name,
                    message=message.record["message"],
                    extra=log_entry
                )

            except Exception:
                # 避免日志记录失败导致业务异常
                pass

        logger.remove()

        # 添加控制台输出
        logger.add(
            sys.stdout,
            format="<green>{time:YYYY-MM-DD HH:mm:ss}</green> | <level>{level: <8}</level> | <cyan>{name}</cyan>:<cyan>{function}</cyan>:<cyan>{line}</cyan> - <level>{message}</level>",
            level="INFO"
        )

        # 添加Redis处理器
        if self.redis_enabled:
            logger.add(
                redis_sink,
                format="{message}",
                level="DEBUG",
                filter=lambda record: current_trace_id.get() != ''
            )

    def set_context(self, trace_id: str, execution_id: str = ""):
        """设置当前执行上下文"""
        if trace_id:
            current_trace_id.set(trace_id)
        if execution_id:
            current_execution_id.set(execution_id)

    def clear_context(self):
        """清除当前执行上下文"""
        current_trace_id.set('')
        current_execution_id.set('')

    def log_execution_start(self, trace_id: str, execution_type: str, details: Dict[str, Any]):
        """记录执行开始"""
        if self.redis_logger:
            self.redis_logger.log_execution_start(trace_id, execution_type, details)

    def log_execution_end(self, trace_id: str, execution_type: str, status: str,
                          duration_ms: int, details: Dict[str, Any]):
        """记录执行结束"""
        if self.redis_logger:
            self.redis_logger.log_execution_end(trace_id, execution_type, status, duration_ms, details)

    def log_operator_execution(self, trace_id: str, operator_info: Dict[str, Any],
                               status: str, duration_ms: int, error: str = None):
        """记录算子执行"""
        if self.redis_logger:
            self.redis_logger.log_operator_execution(trace_id, operator_info, status, duration_ms, error)


@contextmanager
def log_execution_context(trace_id: str, execution_id: str = "", execution_type: str = "流程执行"):
    """执行日志上下文管理器"""
    unified_logger = UnifiedLogger()
    start_time = time.time()

    try:
        # 设置上下文
        unified_logger.set_context(trace_id, execution_id)

        # 记录开始
        unified_logger.log_execution_start(trace_id, execution_type, {
            'trace_id': trace_id,
            'execution_id': execution_id,
            'start_time': time.strftime("%Y-%m-%d %H:%M:%S"),
        })

        # 使用loguru记录开始
        logger.info(f"[执行开始] trace_id={trace_id}, execution_type={execution_type}")

        yield unified_logger

        # 记录成功结束
        duration_ms = int((time.time() - start_time) * 1000)
        unified_logger.log_execution_end(trace_id, execution_type, "success", duration_ms, {
            'duration_ms': duration_ms,
            'end_time': time.strftime("%Y-%m-%d %H:%M:%S"),
        })

        logger.info(f"[执行成功] trace_id={trace_id}, 耗时={duration_ms}ms")

    except Exception as e:
        # 记录失败结束
        duration_ms = int((time.time() - start_time) * 1000)
        unified_logger.log_execution_end(trace_id, execution_type, "fail", duration_ms, {
            'duration_ms': duration_ms,
            'end_time': time.strftime("%Y-%m-%d %H:%M:%S"),
            'error': str(e),
        })

        logger.error(f"[执行失败] trace_id={trace_id}, 错误={e}, 耗时={duration_ms}ms")
        raise

    finally:
        # 清除上下文
        unified_logger.clear_context()


def _extract_trace_id(args, kwargs):
    """从参数中提取trace_id"""
    trace_id = kwargs.get('trace_id')
    if trace_id:
        return trace_id

    for arg in args:
        if hasattr(arg, 'trace_id'):
            return getattr(arg, 'trace_id')

    for key, value in kwargs.items():
        if hasattr(value, 'trace_id'):
            return getattr(value, 'trace_id')

    return None


def _extract_execution_details(args, kwargs, func, execution_type: str) -> Dict[str, Any]:
    """提取执行详情"""
    details = {
        'function': func.__name__,
        'execution_type': execution_type,
    }

    # 对于特定类型的执行，提取更多信息
    if execution_type == "算子执行":
        # 尝试提取算子信息
        for arg in args:
            if hasattr(arg, 'operator_code'):
                details.update({
                    'operator_code': getattr(arg, 'operator_code'),
                    'operator_version': getattr(arg, 'operator_version', 'unknown'),
                })
                break

        for key, value in kwargs.items():
            if key in ['operator_code', 'operator_id']:
                details[key] = value
            elif key == 'req' and hasattr(value, 'operator_code'):
                details['operator_code'] = value.operator_code

    elif execution_type == "流程执行":
        # 尝试提取流程信息
        for arg in args:
            if hasattr(arg, 'flow_json'):
                flow_json = getattr(arg, 'flow_json')
                if hasattr(flow_json, 'nodes'):
                    details['node_count'] = len(flow_json.nodes)
                break
            elif isinstance(arg, dict) and 'flow_json' in arg:
                flow_json = arg['flow_json']
                if 'nodes' in flow_json:
                    details['node_count'] = len(flow_json['nodes'])

    return details


def log_execution_decorator(execution_type: str = "流程执行"):
    """执行日志装饰器"""

    def decorator(func):
        import functools

        @functools.wraps(func)
        async def async_wrapper(*args, **kwargs):
            # 提取trace_id
            trace_id = _extract_trace_id(args, kwargs)
            if not trace_id:
                trace_id = TimeUtils.gen_trace_id()

            # 生成execution_id
            execution_id = f"{func.__name__}_{int(time.time() * 1000)}"

            # 使用上下文管理器
            with log_execution_context(trace_id, execution_id, execution_type):
                return await func(*args, **kwargs)

        @functools.wraps(func)
        def sync_wrapper(*args, **kwargs):
            # 提取trace_id
            trace_id = _extract_trace_id(args, kwargs)
            if not trace_id:
                trace_id = TimeUtils.gen_trace_id()

            # 生成execution_id
            execution_id = f"{func.__name__}_{int(time.time() * 1000)}"

            # 使用上下文管理器
            with log_execution_context(trace_id, execution_id, execution_type):
                return func(*args, **kwargs)

        # 根据函数类型返回对应的包装器
        if inspect.iscoroutinefunction(func):
            return async_wrapper
        else:
            return sync_wrapper

    return decorator


# 特定类型的装饰器
log_flow_execution = lambda func: log_execution_decorator("流程执行")(func)
log_operator_execution = lambda func: log_execution_decorator("算子执行")(func)

# 导出
__all__ = [
    'UnifiedLogger',
    'log_execution_context',
    'log_execution_decorator',
    'log_flow_execution',
    'log_operator_execution'
]
