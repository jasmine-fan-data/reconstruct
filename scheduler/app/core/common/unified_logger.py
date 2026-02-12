# -*- coding: utf-8 -*-

import threading
import time
import traceback
from contextvars import ContextVar
from contextlib import contextmanager
from typing import Dict, Any
from loguru import logger
import inspect
import functools
import multiprocessing
from queue import Empty

from .redis_logger import RedisLogger
from .config_accessor import ConfigAccessor
from ..utils.time_utils import TimeUtils

current_trace_id: ContextVar[str] = ContextVar('trace_id', default='')
current_execution_id: ContextVar[str] = ContextVar('execution_id', default='')
current_service_name: ContextVar[str] = ContextVar('service_name', default='engine_unknown')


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
        self.redis_enabled = redis_config.get('enable_stdout_logs', False)

        # 初始化Redis客户端
        if self.redis_enabled:
            try:
                self.redis_logger = RedisLogger()
                if not self.redis_logger.enabled:
                    logger.warning("Redis日志配置为启用，但客户端初始化后未处于启用状态，请检查Redis连接配置")
                    self.redis_logger = None
                else:
                    logger.info("Redis日志客户端初始化成功，已连接至Redis集群")
            except Exception as e:
                logger.error(f"Redis日志客户端初始化失败: {e}")
                self.redis_logger = None
        else:
            self.redis_logger = None
            logger.info("Redis日志功能已禁用")

        # 设置loguru处理器
        self._setup_loguru_handler()

        logger.info(f"统一日志管理器初始化完成，Redis日志: {'已启用' if self.redis_logger else '已禁用'}")

    def _setup_loguru_handler(self):
        """设置loguru处理器，将stdout日志发送到Redis"""
        if not self.redis_logger:
            return

        def redis_sink(message):
            try:
                trace_id = current_trace_id.get()
                service_name = current_service_name.get()
                if not trace_id:
                    return

                execution_id = current_execution_id.get()
                log_entry = {
                    "log_id": str(time.time_ns()),
                    'timestamp': TimeUtils.get_formatted_time_iso(),
                    "level": message.record["level"].name,
                    "service": service_name,
                    "host": self.redis_logger.host_name,
                    "trace_id": trace_id,
                    "execution_id": execution_id,
                    "logger": message.record["name"],
                    "message": message.record["message"],
                    "source": "stdout",
                    "pid": threading.get_ident(),
                }
                if message.record.get("exception"):
                    log_entry["stack_trace"] = "".join(
                        traceback.format_exception(*message.record["exception"])
                    )
                self.redis_logger._buffer.put(log_entry)
            except Exception:
                pass

        logger.add(
            redis_sink,
            format="{message}",
            level="DEBUG",
            filter=lambda record: current_trace_id.get() != ''
        )

    def set_context(self, trace_id: str, execution_id: str = "", service_name: str = "engine_unknown"):
        if trace_id:
            current_trace_id.set(trace_id)
        if execution_id:
            current_execution_id.set(execution_id)
        if service_name:
            current_service_name.set(service_name)

    def clear_context(self):
        current_trace_id.set('')
        current_execution_id.set('')
        current_service_name.set('engine_unknown')

    def log(self, trace_id: str, level: str, message: str, extra: Dict[str, Any] = None, service_name: str = None):
        """
        统一日志记录接口，输出到控制台（loguru）和Redis
        """
        bound_logger = logger.bind(trace_id=trace_id, service_name=service_name or current_service_name.get())
        if extra:
            bound_logger = bound_logger.bind(**extra)
        bound_logger.opt(depth=1).log(level, message)

        if self.redis_logger and self.redis_logger.enabled:
            actual_service_name = service_name or current_service_name.get()
            self.redis_logger.log(trace_id, level, message, extra, actual_service_name)
        elif self.redis_logger and not self.redis_logger.enabled:
            logger.trace(f"Redis日志未发送: 客户端已初始化但未启用 (trace_id={trace_id})")
        elif not self.redis_logger:
            logger.trace(f"Redis日志未发送: 客户端未初始化 (trace_id={trace_id})")

    def log_execution_start(self, trace_id: str, execution_type: str, details: Dict[str, Any], service_name: str = None):
        if self.redis_logger and self.redis_logger.enabled:
            actual_service_name = service_name if service_name else current_service_name.get()
            self.redis_logger.log_execution_start(trace_id, execution_type, details, actual_service_name)

    def log_execution_end(self, trace_id: str, execution_type: str, status: str,
                          duration_ms: int, details: Dict[str, Any], service_name: str = None):
        if self.redis_logger and self.redis_logger.enabled:
            actual_service_name = service_name if service_name else current_service_name.get()
            self.redis_logger.log_execution_end(trace_id, execution_type, status, duration_ms, details,
                                                actual_service_name)

    def log_operator_execution(self, trace_id: str, operator_info: Dict[str, Any],
                               status: str, duration_ms: int, error: str = None, service_name: str = None):
        if self.redis_logger and self.redis_logger.enabled:
            actual_service_name = service_name if service_name else current_service_name.get()
            self.redis_logger.log_operator_execution(trace_id, operator_info, status, duration_ms, error,
                                                     actual_service_name)


class LogQueueConsumer:
    """日志队列消费者，从多进程队列中读取日志记录并通过UnifiedLogger输出"""

    def __init__(self, log_queue: multiprocessing.Queue):
        self.log_queue = log_queue
        self.unified_logger = UnifiedLogger()
        self.running = True
        self.thread = threading.Thread(target=self._consume, daemon=True, name="LogQueueConsumer")
        self.thread.start()

    def _consume(self):
        while self.running:
            try:
                record = self.log_queue.get(timeout=0.1)
                self._process_record(record)
            except Empty:
                continue
            except Exception as e:
                logger.exception("日志队列消费者异常")
                break

    def _process_record(self, record: Dict[str, Any]):
        trace_id = record.get('trace_id')
        if not trace_id:
            return

        level = record.get('level', 'INFO').upper()
        message = record.get('message', '')
        extra = record.get('extra', {})
        service_name = record.get('service_name', 'engine_operator_child')

        self.unified_logger.log(trace_id, level, message, extra, service_name)

    def stop(self):
        self.running = False
        self.thread.join(timeout=2)


@contextmanager
def log_execution_context(trace_id: str, execution_id: str = "", execution_type: str = "流程执行",
                          service_name: str = "engine_unknown"):
    unified_logger = UnifiedLogger()
    start_time = time.time()

    try:
        unified_logger.set_context(trace_id, execution_id, service_name)
        unified_logger.log_execution_start(trace_id, execution_type, {
            'trace_id': trace_id,
            'execution_id': execution_id,
            'start_time': TimeUtils.get_formatted_time(),
            'service_name': service_name,
        }, service_name)
        logger.info(f"[执行开始] trace_id={trace_id}, execution_type={execution_type}, service={service_name}")

        yield unified_logger

        duration_ms = int((time.time() - start_time) * 1000)
        unified_logger.log_execution_end(trace_id, execution_type, "success", duration_ms, {
            'duration_ms': duration_ms,
            'end_time': TimeUtils.get_formatted_time(),
            'service_name': service_name,
        }, service_name)
        logger.info(f"[执行成功] trace_id={trace_id}, 耗时={duration_ms}ms, service={service_name}")

    except Exception as e:
        duration_ms = int((time.time() - start_time) * 1000)
        unified_logger.log_execution_end(trace_id, execution_type, "fail", duration_ms, {
            'duration_ms': duration_ms,
            'end_time': TimeUtils.get_formatted_time(),
            'error': str(e),
            'service_name': service_name,
        }, service_name)
        logger.error(f"[执行失败] trace_id={trace_id}, 错误={e}, 耗时={duration_ms}ms, service={service_name}")
        raise
    finally:
        unified_logger.clear_context()


def _extract_trace_id(args, kwargs):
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
    details = {'function': func.__name__, 'execution_type': execution_type}
    if execution_type == "算子执行":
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


def log_execution_decorator(execution_type: str = "流程执行", service_name: str = None):
    def decorator(func):
        @functools.wraps(func)
        async def async_wrapper(*args, **kwargs):
            trace_id = _extract_trace_id(args, kwargs) or TimeUtils.gen_trace_id()
            execution_id = f"{func.__name__}_{int(time.time() * 1000)}"
            final_service_name = service_name
            if not final_service_name:
                if execution_type == "流程执行":
                    final_service_name = "engine_template"
                elif execution_type == "算子执行":
                    final_service_name = "engine_operator"
                else:
                    final_service_name = "engine_unknown"
            with log_execution_context(trace_id, execution_id, execution_type, final_service_name):
                return await func(*args, **kwargs)

        @functools.wraps(func)
        def sync_wrapper(*args, **kwargs):
            trace_id = _extract_trace_id(args, kwargs) or TimeUtils.gen_trace_id()
            execution_id = f"{func.__name__}_{int(time.time() * 1000)}"
            final_service_name = service_name
            if not final_service_name:
                if execution_type == "流程执行":
                    final_service_name = "engine_template"
                elif execution_type == "算子执行":
                    final_service_name = "engine_operator"
                else:
                    final_service_name = "engine_unknown"
            with log_execution_context(trace_id, execution_id, execution_type, final_service_name):
                return func(*args, **kwargs)

        if inspect.iscoroutinefunction(func):
            return async_wrapper
        else:
            return sync_wrapper
    return decorator


log_flow_execution = lambda func: log_execution_decorator("流程执行", "engine_template")(func)
log_operator_execution = lambda func: log_execution_decorator("算子执行", "engine_operator")(func)

__all__ = [
    'UnifiedLogger',
    'LogQueueConsumer',
    'log_execution_context',
    'log_execution_decorator',
    'log_flow_execution',
    'log_operator_execution'
]