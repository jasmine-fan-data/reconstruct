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

# ---------- 子进程内多槽算子缓存（命名空间隔离）----------
#
# 设计思路：
#   每个算子加载后，其子模块以 "{namespace}.{module_name}" 为 key 持久保存在
#   sys.modules 中，namespace 由算子目录名 + hash 前缀唯一生成。
#   不同算子哪怕有同名的 utils.py、config.py 等，因 namespace 不同不会互相覆盖，
#   所有算子的模块可在同一子进程内长期共存。
#
#   run_func 通过其 __globals__ 直接持有所有 import 对象的引用，执行时无需
#   重新查找 sys.modules，缓存命中后直接调用即可。
#
#   对于在 run() 函数内部做动态 import 的算子（如 importlib.import_module），
#   执行前会临时把该算子的命名空间模块恢复为短名 alias，执行结束后清理，
#   确保动态 import 也能找到正确的模块。
#
# key:   cache_key = operator_dir_str + "#" + cache_version
# value: {'run_func': Callable, 'namespace': str, 'operator_name': str}
_operator_cache: Dict[str, Dict] = {}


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
        :param cache_version:   算子版本标识（通常传 package_file_hash）。
                                hash 变化时子进程会重新 import 算子代码，实现热更新感知。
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

                queue = cls._log_queue or _log_queue
                if queue is None:
                    logger.error("进程池创建时日志队列未设置，算子日志将无法发送到父进程")
                else:
                    logger.info(f"进程池创建时使用日志队列: {queue}")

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
        signal.signal(signal.SIGINT, signal.SIG_IGN)

        cls._log_queue = queue
        global _log_queue
        _log_queue = queue

        cls._setup_child_logging_once()

        logger.debug(f"子进程初始化完成，PID: {os.getpid()}，日志队列已设置")

    @classmethod
    def _setup_child_logging_once(cls):
        """在子进程中初始化日志捕获"""
        if getattr(cls, '_logging_initialized', False):
            return

        queue = cls._log_queue or _log_queue
        if queue is None:
            logger.warning("子进程日志队列未设置，算子日志将无法发送到父进程")
            return

        try:
            # ---------- 配置标准logging ----------
            root_logger = logging.getLogger()
            root_logger.setLevel(logging.DEBUG)

            for handler in root_logger.handlers[:]:
                root_logger.removeHandler(handler)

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
            loguru.logger.remove()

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

        采用多槽缓存 + 命名空间隔离策略：
        - 子进程缓存所有执行过的算子，不限数量（多槽）。
        - 每个算子的子模块以 "{namespace}.{module_name}" 注册到 sys.modules，
          namespace 由算子目录名 + hash 前缀唯一生成，不同算子同名模块互不干扰。
        - 缓存命中后直接调用 run_func，无需 import，延迟接近直接执行 main.py。
        - 对 run() 内部的动态 import，执行期间临时恢复短名 alias，结束后清除。
        """
        pid = os.getpid()
        operator_dir = Path(operator_dir_str)
        start_time = time.time()

        cache_key = f"{operator_dir_str}#{cache_version}" if cache_version else operator_dir_str

        global _operator_cache

        try:
            # ---- 判断是否命中多槽缓存 ----
            if cache_key in _operator_cache:
                entry = _operator_cache[cache_key]
                run_func = entry['run_func']
                namespace = entry['namespace']      # 执行阶段 alias 恢复时需要用到
                operator_name = entry['operator_name']
                logger.debug(
                    f"[PID:{pid}] 命中多槽缓存，跳过 import: {operator_name} "
                    f"(当前缓存算子数: {len(_operator_cache)})"
                )
                cls._current_trace_id = trace_id or ''
                cls._current_operator_name = operator_name

            else:
                # ---- 缓存未命中，首次加载 ----
                if not operator_dir.exists():
                    return {"error": f"算子目录不存在: {operator_dir}", "type": "DirectoryNotFoundError"}

                main_file = operator_dir / "main.py"
                if not main_file.exists():
                    return {"error": f"main.py不存在: {main_file}", "type": "FileNotFoundError"}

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

                logger.debug(f"[PID:{pid}] 首次加载算子: {operator_name} v{operator_version}")

                # 生成该算子的唯一命名空间前缀
                namespace = cls._build_namespace(operator_dir.name, cache_version)

                # 将算子目录置于 sys.path 最前，确保 import 优先从此处加载
                sys.path.insert(0, operator_dir_str)

                # 记录加载前已有的模块 key，用于加载后识别新增模块
                modules_before = set(sys.modules.keys())

                # 加载 main 模块
                module_name = f"_opns_main_{namespace}"
                spec = importlib.util.spec_from_file_location(
                    module_name,
                    str(main_file),
                    submodule_search_locations=[operator_dir_str]
                )
                if spec is None:
                    if operator_dir_str in sys.path:
                        sys.path.remove(operator_dir_str)
                    return {"error": f"无法创建模块spec: {main_file}", "type": "ImportError"}

                module = importlib.util.module_from_spec(spec)
                module.__dict__.update({
                    '__name__': module_name,
                    '__file__': str(main_file),
                    '__package__': None,
                    '__doc__': None,
                })
                sys.modules[module_name] = module
                spec.loader.exec_module(module)

                run_func = cls._find_run_function(module)
                if not run_func:
                    sys.modules.pop(module_name, None)
                    if operator_dir_str in sys.path:
                        sys.path.remove(operator_dir_str)
                    return {"error": "模块中没有找到run函数", "type": "AttributeError"}

                run_func._operator_name = operator_name

                # 将加载期间新增的、属于当前算子目录的子模块
                # 从短名迁移到命名空间名，防止被其他算子的同名模块覆盖
                new_keys = set(sys.modules.keys()) - modules_before
                for mod_key in list(new_keys):
                    mod = sys.modules.get(mod_key)
                    if mod is None:
                        continue
                    mod_file = getattr(mod, '__file__', None) or ''
                    if operator_dir_str in mod_file:
                        ns_key = f"{namespace}.{mod_key}"
                        sys.modules[ns_key] = mod       # 注册命名空间版本（持久保存）
                        sys.modules.pop(mod_key, None)  # 删除短名版本，避免后续算子命中旧缓存
                        logger.debug(f"[PID:{pid}] 子模块命名空间化: {mod_key} -> {ns_key}")

                # main 模块从 sys.modules 移除（run_func 已持有引用，不再需要）
                sys.modules.pop(module_name, None)

                # 算子目录从 sys.path 移除（子模块已全部加载完毕）
                if operator_dir_str in sys.path:
                    sys.path.remove(operator_dir_str)

                # 写入多槽缓存
                _operator_cache[cache_key] = {
                    'run_func': run_func,
                    'namespace': namespace,
                    'operator_name': operator_name,
                }
                logger.debug(
                    f"[PID:{pid}] 算子写入多槽缓存: {operator_name}, "
                    f"当前缓存算子数: {len(_operator_cache)}"
                )

            # ---- 执行算子 ----
            # run_func 的 __globals__ 在加载时已持有所有静态 import 的引用，
            # 执行时直接调用即可，无需操作 sys.modules。
            logger.debug(f"[PID:{pid}] 执行算子: {operator_name}")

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
            # 异常时从缓存移除该算子，避免下次复用到损坏状态
            _operator_cache.pop(cache_key, None)
            return {
                "error": str(e),
                "type": type(e).__name__,
                "traceback": tb.format_exc(),
                "execution_time": execution_time
            }
        finally:
            cls._current_trace_id = ''
            cls._current_operator_name = ''

    @staticmethod
    def _build_namespace(dir_name: str, cache_version: str = None) -> str:
        """
        生成算子模块命名空间前缀。
        由算子目录名（清理后取前 20 字符）+ cache_version 前 8 字符组成，
        确保同一算子不同版本也有不同命名空间，不同算子之间也不会冲突。
        """
        safe_name = ''.join(c if c.isalnum() else '_' for c in dir_name[:20])
        version_suffix = cache_version[:8] if cache_version else 'default'
        return f"_opns_{safe_name}_{version_suffix}"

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