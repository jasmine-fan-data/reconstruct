# -*- coding: utf-8 -*-

import asyncio
import inspect
import multiprocessing
import traceback
import signal
import importlib.util
import importlib
import time
import logging
import sys
import os
from typing import Optional, Callable, Any, Dict
from loguru import logger
import traceback as tb
from pathlib import Path

from ..common.config_accessor import ConfigAccessor

# ---------- 全局日志队列 ----------
_log_queue = None

# ---------- 子进程内单槽算子缓存 ----------
# 每个子进程只保留"最近一次"加载的算子信息。
# 连续调用同一算子时直接复用 run 函数，无需重复 import；
# 切换到不同算子时先清理上一个算子的模块，再加载新算子，确保互不污染。
_cached_operator_key: Optional[str] = None       # 当前缓存的算子唯一标识
_cached_operator_dir: Optional[str] = None       # 当前缓存的算子目录路径
_cached_run_func: Optional[Callable] = None      # 当前缓存的 run 函数


class ProcessSandbox:
    """进程级算子沙箱环境，确保每个算子在独立进程中运行"""

    # 配置访问器
    _config_accessor = None

    # 进程池实例
    _process_pool = None
    _pool_lock = asyncio.Lock()

    # 日志队列
    _log_queue = None

    @classmethod
    def set_log_queue(cls, queue):
        """设置日志队列（在父进程中调用）"""
        cls._log_queue = queue
        global _log_queue
        _log_queue = queue
        logger.info(f"进程沙箱日志队列已设置，队列对象: {queue}")

    @classmethod
    def _get_config(cls):
        if cls._config_accessor is None:
            cls._config_accessor = ConfigAccessor()
        return cls._config_accessor

    @classmethod
    def _get_pool_config(cls):
        config_accessor = ConfigAccessor()
        process_pool_config = config_accessor.process_pool

        pool_size = process_pool_config.get('pool_size')
        # max_tasks_per_child 允许配置为 null/None，表示子进程不限制任务数
        max_tasks_per_child = process_pool_config.get('max_tasks_per_child')
        process_timeout = process_pool_config.get('process_timeout')

        if not pool_size or not process_timeout:
            logger.warning(f"进程池配置不完整: pool_size={pool_size}, "
                           f"max_tasks_per_child={max_tasks_per_child}, "
                           f"process_timeout={process_timeout}")

        return {
            'pool_size': pool_size,
            # None 表示不限制，传给 maxtasksperchild 时直接用 None 即可
            'max_tasks_per_child': max_tasks_per_child if max_tasks_per_child else None,
            'process_timeout': process_timeout
        }

    @classmethod
    async def load_and_execute(cls, operator_dir: Path, inputs: Dict[str, Any],
                               trace_id: str = None,
                               cache_version: str = None) -> Any:
        """
        在进程池中加载并执行算子。

        :param operator_dir:    算子本地目录
        :param inputs:          算子输入参数
        :param trace_id:        链路追踪 ID
        :param cache_version:   算子版本标识（通常传 package_file_hash），用于
                                控制子进程内的模块缓存失效。相同目录但 hash 不同时
                                会强制重新 import，实现热更新感知。
                                不传则以目录路径为 key，不感知版本变化。
        """
        logger.info(f"进程沙箱加载执行算子: {operator_dir.name}")

        try:
            pool_config = cls._get_pool_config()
            process_timeout = pool_config['process_timeout']
            if process_timeout is None:
                raise ValueError("进程池配置 process_timeout 未设置，请检查配置文件")

            pool = await cls._get_process_pool()
            operator_dir_str = str(operator_dir.resolve())

            loop = asyncio.get_event_loop()
            result = await loop.run_in_executor(
                None,
                lambda: pool.apply_async(
                    cls._execute_in_child_process,
                    (operator_dir_str, inputs, trace_id, cache_version)
                ).get(timeout=process_timeout)
            )

            if isinstance(result, dict) and "error" in result:
                error_msg = result["error"]
                error_type = result.get("type", "UnknownError")
                raise RuntimeError(f"算子执行失败 ({error_type}): {error_msg}")

            logger.info(f"进程沙箱执行成功: {operator_dir.name}")
            return result

        except multiprocessing.TimeoutError:
            timeout = pool_config['process_timeout']
            logger.error(f"算子执行超时: {operator_dir.name}, 超时时间: {timeout}秒")
            raise TimeoutError(f"算子执行超时: {timeout}秒")
        except Exception as e:
            logger.error(f"进程沙箱执行失败: {operator_dir.name}, error: {e}")
            logger.error(f"详细堆栈: {traceback.format_exc()}")
            raise

    @classmethod
    async def _get_process_pool(cls):
        async with cls._pool_lock:
            if cls._process_pool is None:
                pool_config = cls._get_pool_config()
                pool_size = pool_config['pool_size']
                max_tasks_per_child = pool_config['max_tasks_per_child']

                if pool_size is None:
                    raise ValueError("进程池配置 pool_size 未设置，请检查配置文件")

                # 获取日志队列，必须在创建进程池前设置
                queue = cls._log_queue or _log_queue
                if queue is None:
                    logger.error("进程池创建时日志队列未设置，算子日志将无法发送到父进程")
                else:
                    logger.info(f"进程池创建时使用日志队列: {queue}")

                # 创建进程池，将日志队列传递给子进程初始化函数
                # maxtasksperchild=None 表示子进程不限制处理任务数，避免频繁重建进程
                cls._process_pool = multiprocessing.Pool(
                    processes=pool_size,
                    maxtasksperchild=max_tasks_per_child,
                    initializer=cls._child_process_init,
                    initargs=(queue,)
                )
                logger.info(
                    f"创建进程池，进程数: {pool_size}, "
                    f"max_tasks_per_child: {max_tasks_per_child or '不限制'}"
                )
            return cls._process_pool

    @classmethod
    def _child_process_init(cls, queue):
        """子进程初始化函数，接收队列参数"""
        # 设置子进程信号处理
        signal.signal(signal.SIGINT, signal.SIG_IGN)

        # 将队列存储到类属性和全局变量，供日志处理器使用
        cls._log_queue = queue
        global _log_queue
        _log_queue = queue

        # 初始化子进程日志捕获
        cls._setup_child_logging_once()

        logger.debug(f"子进程初始化完成，PID: {os.getpid()}，日志队列已设置")

    @classmethod
    def _setup_child_logging_once(cls):
        """在子进程中初始化日志捕获"""
        if getattr(cls, '_logging_initialized', False):
            return

        # 从类属性获取队列
        queue = cls._log_queue or _log_queue
        if queue is None:
            logger.warning("子进程日志队列未设置，算子日志将无法发送到父进程")
            return

        try:
            # ---------- 配置标准logging ----------
            root_logger = logging.getLogger()
            root_logger.setLevel(logging.DEBUG)

            # 移除所有现有处理器（避免重复）
            for handler in root_logger.handlers[:]:
                root_logger.removeHandler(handler)

            # 添加自定义队列处理器
            class QueueLogHandler(logging.Handler):
                def emit(self, record):
                    try:
                        trace_id = getattr(cls, '_current_trace_id', '')
                        operator_name = getattr(cls, '_current_operator_name', '')
                        if not trace_id:
                            return

                        message = self.format(record)
                        log_record = {
                            'trace_id': trace_id,
                            'level': record.levelname,
                            'message': f"[{operator_name}] {message}",
                            'extra': {
                                'operator': operator_name,
                                'pid': os.getpid(),
                                'thread': record.threadName,
                                'filename': record.filename,
                                'lineno': record.lineno,
                                'funcName': record.funcName,
                            },
                            'service_name': 'engine_operator_child'
                        }
                        queue.put(log_record)
                    except Exception:
                        pass

            cls._queue_handler = QueueLogHandler()
            cls._queue_handler.setLevel(logging.DEBUG)
            formatter = logging.Formatter('%(message)s')
            cls._queue_handler.setFormatter(formatter)
            root_logger.addHandler(cls._queue_handler)

            # ---------- 配置loguru ----------
            import loguru

            # 移除loguru现有的所有sink
            loguru.logger.remove()

            # 添加队列sink
            def loguru_queue_sink(message):
                try:
                    trace_id = getattr(cls, '_current_trace_id', '')
                    operator_name = getattr(cls, '_current_operator_name', '')
                    if not trace_id:
                        return

                    log_record = {
                        'trace_id': trace_id,
                        'level': message.record["level"].name,
                        'message': f"[{operator_name}] {message.record['message']}",
                        'extra': {
                            'operator': operator_name,
                            'pid': os.getpid(),
                            'thread': message.record.get('thread', {}).get('name', 'unknown'),
                            'filename': message.record.get('file', {}).get('name', 'unknown'),
                            'lineno': message.record.get('line', 0),
                            'function': message.record.get('function', 'unknown'),
                        },
                        'service_name': 'engine_operator_child'
                    }
                    queue.put(log_record)
                except Exception:
                    pass

            loguru.logger.add(loguru_queue_sink, format="{message}", level="DEBUG")

            cls._logging_initialized = True
            logger.debug(f"子进程日志队列初始化完成，PID: {os.getpid()}")

        except Exception as e:
            logger.warning(f"设置子进程日志队列失败: {e}")

    @classmethod
    def _execute_in_child_process(cls, operator_dir_str: str, inputs: Dict[str, Any],
                                   trace_id: str = None,
                                   cache_version: str = None) -> Dict[str, Any]:
        """
        在子进程中执行算子。

        采用单槽缓存策略：
        - 子进程只记住"最近一次"加载的算子（key = 目录路径 + hash）。
        - 连续调用同一算子：缓存命中，直接执行，跳过 import，大幅提速。
        - 切换到不同算子：先清理上一个算子在 sys.modules 中的所有模块，
          再 import 新算子并更新缓存，确保算子之间完全隔离、互不污染。
        """
        pid = os.getpid()
        operator_dir = Path(operator_dir_str)
        start_time = time.time()

        # 构造缓存 key：目录路径 + 版本 hash（hash 变化即触发重新加载）
        cache_key = f"{operator_dir_str}#{cache_version}" if cache_version else operator_dir_str

        # 引用子进程级全局单槽缓存变量
        global _cached_operator_key, _cached_operator_dir, _cached_run_func

        original_sys_path = sys.path.copy()

        try:
            # ---- 判断是否命中单槽缓存 ----
            if cache_key == _cached_operator_key and _cached_run_func is not None:
                # 同一算子，直接复用已加载的 run 函数
                run_func = _cached_run_func
                operator_name = getattr(run_func, '_operator_name', operator_dir.name)
                logger.debug(f"[PID:{pid}] 命中单槽缓存，跳过 import: {operator_name}")
                cls._current_trace_id = trace_id or ''
                cls._current_operator_name = operator_name
            else:
                # 切换到不同算子（或首次执行）：
                # 先清理上一个算子留在 sys.modules 中的所有模块，防止跨算子污染
                if _cached_operator_dir is not None:
                    cls._cleanup_module_cache(_cached_operator_dir)
                    if _cached_operator_dir in sys.path:
                        sys.path.remove(_cached_operator_dir)
                    importlib.invalidate_caches()
                    logger.debug(f"[PID:{pid}] 已清理上一个算子的模块缓存: {_cached_operator_dir}")

                # ---- 校验算子目录 ----
                if not operator_dir.exists():
                    return {
                        "error": f"算子目录不存在: {operator_dir}",
                        "type": "DirectoryNotFoundError"
                    }

                main_file = operator_dir / "main.py"
                if not main_file.exists():
                    return {
                        "error": f"main.py不存在: {main_file}",
                        "type": "FileNotFoundError"
                    }

                # 读取 operator.yml（轻量，不涉及 import）
                config = {}
                operator_yml = operator_dir / "operator.yml"
                if operator_yml.exists():
                    import yaml
                    with open(operator_yml, 'r', encoding='utf-8') as f:
                        config = yaml.safe_load(f) or {}

                operator_name = config.get('operator_name', operator_dir.name)
                operator_version = config.get('operator_version', 'unknown')

                cls._current_trace_id = trace_id or ''
                cls._current_operator_name = operator_name

                logger.debug(f"[PID:{pid}] 加载算子: {operator_name} v{operator_version}")

                # 将算子目录加入 sys.path
                sys.path.insert(0, operator_dir_str)

                module_name = f"operator_{operator_dir.name}_{cache_version or 'default'}"

                spec = importlib.util.spec_from_file_location(
                    module_name,
                    str(main_file),
                    submodule_search_locations=[operator_dir_str]
                )
                if spec is None:
                    return {
                        "error": f"无法创建模块spec: {main_file}",
                        "type": "ImportError"
                    }

                module = importlib.util.module_from_spec(spec)
                module.__dict__.update({
                    '__name__': module_name,
                    '__file__': str(main_file),
                    '__package__': None,
                    '__doc__': None,
                })
                spec.loader.exec_module(module)

                run_func = cls._find_run_function(module)
                if not run_func:
                    return {
                        "error": "模块中没有找到run函数",
                        "type": "AttributeError"
                    }

                run_func._operator_name = operator_name

                # 更新单槽缓存
                _cached_operator_key = cache_key
                _cached_operator_dir = operator_dir_str
                _cached_run_func = run_func
                logger.debug(f"[PID:{pid}] 算子已加载并写入单槽缓存: {operator_name}")

            # ---- 执行算子 ----
            logger.debug(f"[PID:{pid}] 执行算子: {getattr(run_func, '_operator_name', operator_dir.name)}")

            if inspect.iscoroutinefunction(run_func):
                loop = asyncio.new_event_loop()
                asyncio.set_event_loop(loop)
                try:
                    result = loop.run_until_complete(run_func(inputs))
                finally:
                    loop.close()
            else:
                result = run_func(inputs)

            if isinstance(result, dict):
                code = result.get('code')
                if code not in [200, 206, None]:
                    error_msg = result.get('msg', '算子执行失败')
                    return {
                        "error": f"算子执行失败: {error_msg}",
                        "type": "OperatorError",
                        "result": result
                    }

            execution_time = time.time() - start_time
            logger.debug(f"[PID:{pid}] 算子执行完成，耗时: {execution_time:.3f}秒")
            return result

        except Exception as e:
            execution_time = time.time() - start_time
            logger.error(f"[PID:{pid}] 算子执行异常，耗时: {execution_time:.3f}秒，错误: {e}")
            # 执行异常时清空单槽缓存，避免下次复用到损坏状态的模块
            _cached_operator_key = None
            _cached_operator_dir = None
            _cached_run_func = None
            return {
                "error": str(e),
                "type": type(e).__name__,
                "traceback": tb.format_exc(),
                "execution_time": execution_time
            }
        finally:
            # 仅重置当次请求的上下文标识；sys.path 和模块缓存由单槽逻辑统一管理
            cls._current_trace_id = ''
            cls._current_operator_name = ''

    @staticmethod
    def _cleanup_module_cache(operator_dir_str: str):
        """清理指定算子目录在 sys.modules 中的所有相关模块"""
        modules_to_remove = []
        for module_name in list(sys.modules.keys()):
            module = sys.modules[module_name]
            if hasattr(module, '__file__') and module.__file__:
                if operator_dir_str in module.__file__:
                    modules_to_remove.append(module_name)

        for module_name in modules_to_remove:
            try:
                del sys.modules[module_name]
            except KeyError:
                pass

        importlib.invalidate_caches()

    @staticmethod
    def _find_run_function(module) -> Optional[Callable]:
        if hasattr(module, "run") and callable(module.run):
            return module.run
        elif "run" in module.__dict__ and callable(module.__dict__["run"]):
            return module.__dict__["run"]
        for key, value in module.__dict__.items():
            if callable(value) and value.__name__ == "run":
                return value
        return None

    @classmethod
    async def warmup(cls):
        """
        预热进程池：在服务启动阶段提前创建所有工作进程，
        避免首次真实请求时承担进程初始化开销。
        """
        logger.info("开始预热进程池...")
        pool = await cls._get_process_pool()

        # 向每个工作进程各投递一个空任务，触发实际的进程创建和初始化
        pool_config = cls._get_pool_config()
        pool_size = pool_config['pool_size'] or 1

        loop = asyncio.get_event_loop()
        tasks = [
            loop.run_in_executor(
                None,
                lambda: pool.apply_async(_noop_warmup_task).get(timeout=30)
            )
            for _ in range(pool_size)
        ]
        await asyncio.gather(*tasks, return_exceptions=True)
        logger.info(f"进程池预热完成，{pool_size} 个工作进程已就绪")

    @classmethod
    async def shutdown(cls):
        async with cls._pool_lock:
            if cls._process_pool:
                logger.info("关闭进程池...")
                cls._process_pool.close()
                cls._process_pool.join()
                cls._process_pool = None
                logger.info("进程池已关闭")


def _noop_warmup_task():
    """进程池预热用的空任务，在子进程中执行，触发进程初始化"""
    return {"warmup": True, "pid": os.getpid()}