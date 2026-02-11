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
import io
import sys
import os
import json
from typing import Optional, Callable, Any, Dict
from loguru import logger
import traceback as tb
from pathlib import Path
import uuid

from ..common.config_accessor import ConfigAccessor
from ..common.redis_logger import RedisLogger


class ProcessSandbox:
    """进程级算子沙箱环境，确保每个算子在独立进程中运行"""

    # 配置访问器
    _config_accessor = None

    # 进程池实例
    _process_pool = None
    _pool_lock = asyncio.Lock()

    @classmethod
    def _get_config(cls):
        """获取配置"""
        if cls._config_accessor is None:
            cls._config_accessor = ConfigAccessor()
        return cls._config_accessor

    @classmethod
    def _get_pool_config(cls):
        """从配置文件获取进程池配置"""
        config_accessor = ConfigAccessor()
        process_pool_config = config_accessor.process_pool

        pool_size = process_pool_config.get('pool_size')
        max_tasks_per_child = process_pool_config.get('max_tasks_per_child')
        process_timeout = process_pool_config.get('process_timeout')

        if not pool_size or not max_tasks_per_child or not process_timeout:
            logger.warning(f"进程池配置不完整: pool_size={pool_size}, "
                           f"max_tasks_per_child={max_tasks_per_child}, "
                           f"process_timeout={process_timeout}")

        return {
            'pool_size': pool_size,
            'max_tasks_per_child': max_tasks_per_child,
            'process_timeout': process_timeout
        }

    @classmethod
    async def load_and_execute(cls, operator_dir: Path, inputs: Dict[str, Any], trace_id: str = None) -> Any:
        """在独立进程中加载并执行算子"""
        logger.info(f"进程沙箱加载执行算子: {operator_dir.name}")

        try:
            # 获取进程池配置
            pool_config = cls._get_pool_config()
            process_timeout = pool_config['process_timeout']

            if process_timeout is None:
                raise ValueError("进程池配置 process_timeout 未设置，请检查配置文件")

            # 获取进程池
            pool = await cls._get_process_pool()

            # 准备执行参数
            operator_dir_str = str(operator_dir.resolve())

            # 在事件循环中运行进程池任务
            loop = asyncio.get_event_loop()

            # 使用apply_async实现异步执行，传递trace_id
            result = await loop.run_in_executor(
                None,
                lambda: pool.apply_async(
                    cls._execute_in_child_process,
                    (operator_dir_str, inputs, trace_id)
                ).get(timeout=process_timeout)
            )

            if isinstance(result, dict) and "error" in result:
                error_msg = result["error"]
                error_type = result.get("type", "UnknownError")
                raise RuntimeError(f"算子执行失败 ({error_type}): {error_msg}")

            logger.info(f"进程沙箱执行成功: {operator_dir.name}")
            return result

        except multiprocessing.TimeoutError:
            pool_config = cls._get_pool_config()
            timeout = pool_config['process_timeout']
            logger.error(f"算子执行超时: {operator_dir.name}, 超时时间: {timeout}秒")
            raise TimeoutError(f"算子执行超时: {timeout}秒")
        except Exception as e:
            logger.error(f"进程沙箱执行失败: {operator_dir.name}, error: {e}")
            logger.error(f"详细堆栈: {traceback.format_exc()}")
            raise

    @classmethod
    async def _get_process_pool(cls):
        """获取或创建进程池"""
        async with cls._pool_lock:
            if cls._process_pool is None:
                # 获取进程池配置
                pool_config = cls._get_pool_config()

                pool_size = pool_config['pool_size']
                max_tasks_per_child = pool_config['max_tasks_per_child']

                if pool_size is None:
                    raise ValueError("进程池配置 pool_size 未设置，请检查配置文件")
                if max_tasks_per_child is None:
                    raise ValueError("进程池配置 max_tasks_per_child 未设置，请检查配置文件")

                # 创建进程池
                cls._process_pool = multiprocessing.Pool(
                    processes=pool_size,
                    maxtasksperchild=max_tasks_per_child,
                    initializer=cls._child_process_init
                )
                logger.info(f"创建进程池执行算子，进程数: {pool_size}")
            return cls._process_pool

    @staticmethod
    def _child_process_init():
        """子进程初始化函数"""
        # 设置子进程信号处理
        signal.signal(signal.SIGINT, signal.SIG_IGN)
        logger.debug(f"子进程初始化完成，PID: {os.getpid()}")

    @staticmethod
    def _setup_child_logging(trace_id: str, operator_name: str):
        """设置子进程日志捕获"""
        try:
            # 创建子进程专用的RedisLogger
            redis_logger = RedisLogger()

            if not redis_logger.enabled:
                return None

            # 设置日志捕获器
            class RedisLogHandler(logging.Handler):
                """自定义日志处理器，将日志发送到Redis"""

                def __init__(self, redis_logger, trace_id, operator_name):
                    super().__init__()
                    self.redis_logger = redis_logger
                    self.trace_id = trace_id
                    self.operator_name = operator_name

                def emit(self, record):
                    try:
                        # 格式化日志消息
                        message = self.format(record)

                        # 发送到Redis
                        self.redis_logger.log(
                            trace_id=self.trace_id,
                            level=record.levelname,
                            message=f"[{self.operator_name}] {message}",
                            extra={
                                'operator': self.operator_name,
                                'pid': os.getpid(),
                                'thread': record.threadName if hasattr(record, 'threadName') else 'unknown',
                                'filename': record.filename if hasattr(record, 'filename') else 'unknown',
                                'lineno': record.lineno if hasattr(record, 'lineno') else 0,
                            },
                            service_name="engine_operator_child"
                        )
                    except Exception as e:
                        # 防止日志记录失败导致算子异常
                        pass

                def format(self, record):
                    # 简单的日志格式化
                    return f"{record.levelname}: {record.getMessage()}"

            # 设置Python标准logging
            root_logger = logging.getLogger()
            root_logger.setLevel(logging.INFO)

            # 移除所有现有的处理器，避免重复添加
            for handler in root_logger.handlers[:]:
                root_logger.removeHandler(handler)

            # 添加Redis处理器
            redis_handler = RedisLogHandler(redis_logger, trace_id, operator_name)
            redis_handler.setLevel(logging.INFO)
            root_logger.addHandler(redis_handler)

            # 设置loguru的sink（如果算子使用loguru）
            try:
                import loguru

                # 移除loguru现有的sink，避免重复
                loguru.logger.remove()

                # 创建loguru处理器
                def loguru_sink(message):
                    try:
                        redis_logger.log(
                            trace_id=trace_id,
                            level=message.record["level"].name,
                            message=f"[{operator_name}] {message.record['message']}",
                            extra={
                                'operator': operator_name,
                                'pid': os.getpid(),
                                'thread': message.record.get('thread', {}).get('name', 'unknown'),
                                'filename': message.record.get('file', {}).get('name', 'unknown'),
                                'lineno': message.record.get('line', 0),
                            },
                            service_name="engine_operator_child"
                        )
                    except Exception:
                        pass

                # 添加loguru sink
                loguru.logger.add(
                    loguru_sink,
                    format="{message}",
                    level="DEBUG"
                )

                # 同时添加控制台输出以便调试
                loguru.logger.add(
                    sys.stdout,
                    format="<green>{time:YYYY-MM-DD HH:mm:ss}</green> | <level>{level: <8}</level> | <cyan>{name}</cyan>:<cyan>{function}</cyan>:<cyan>{line}</cyan> - <level>{message}</level>",
                    level="INFO"
                )

            except ImportError:
                pass

            return redis_logger

        except Exception as e:
            logger.warning(f"设置子进程日志捕获失败: {e}")
            return None

    @staticmethod
    def _cleanup_module_cache(operator_dir_str: str):
        """清理与指定算子目录相关的模块缓存"""
        modules_to_remove = []
        for module_name in list(sys.modules.keys()):
            module = sys.modules[module_name]
            if hasattr(module, '__file__') and module.__file__:
                if operator_dir_str in module.__file__:
                    modules_to_remove.append(module_name)

        # 先收集再删除，避免在迭代时修改字典
        for module_name in modules_to_remove:
            try:
                del sys.modules[module_name]
            except KeyError:
                pass

        # 清理importlib的缓存
        importlib.invalidate_caches()

    @staticmethod
    def _execute_in_child_process(operator_dir_str: str, inputs: Dict[str, Any], trace_id: str = None) -> Dict[
        str, Any]:
        """在子进程中执行的实际函数"""

        pid = os.getpid()
        operator_dir = Path(operator_dir_str)
        start_time = time.time()

        # 保存原始的sys.path，用于最后恢复
        original_sys_path = sys.path.copy()

        # 重定向标准输出和错误
        original_stdout = sys.stdout
        original_stderr = sys.stderr
        suppressed_output = io.StringIO()

        sys.stdout = suppressed_output
        sys.stderr = suppressed_output

        try:
            # 1. 清理之前的模块缓存
            ProcessSandbox._cleanup_module_cache(operator_dir_str)

            # 2. 重置sys.path为原始状态
            sys.path.clear()
            sys.path.extend(original_sys_path)

            # 3. 检查算子目录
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

            # 4. 加载算子配置
            config = {}
            operator_yml = operator_dir / "operator.yml"
            if operator_yml.exists():
                import yaml
                with open(operator_yml, 'r', encoding='utf-8') as f:
                    config = yaml.safe_load(f) or {}

            operator_name = config.get('operator_name', operator_dir.name)
            operator_version = config.get('operator_version', 'unknown')

            logger.debug(f"[PID:{pid}] 加载算子: {operator_name} v{operator_version}")

            # 5. 设置子进程日志捕获
            redis_logger = ProcessSandbox._setup_child_logging(trace_id, operator_name)

            # 6. 将算子目录添加到Python路径的最前面
            if operator_dir_str not in sys.path:
                sys.path.insert(0, operator_dir_str)

            # 7. 生成唯一的模块名避免冲突
            module_name = f"operator_{operator_dir.name}_{uuid.uuid4().hex[:8]}"

            # 8. 使用importlib加载模块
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

            # 9. 设置模块属性
            module.__dict__.update({
                '__name__': module_name,
                '__file__': str(main_file),
                '__package__': None,
                '__doc__': None,
            })

            # 10. 执行模块代码
            spec.loader.exec_module(module)

            # 11. 查找run函数
            run_func = ProcessSandbox._find_run_function(module)
            if not run_func:
                return {
                    "error": f"模块中没有找到run函数",
                    "type": "AttributeError"
                }

            # 12. 执行算子函数
            logger.debug(f"[PID:{pid}] 执行算子: {operator_name}")

            # 检查是否是异步函数
            if inspect.iscoroutinefunction(run_func):
                # 在子进程中创建事件循环运行异步函数
                loop = asyncio.new_event_loop()
                asyncio.set_event_loop(loop)
                try:
                    # 记录算子开始执行
                    if redis_logger and redis_logger.enabled:
                        redis_logger.log_operator_execution(
                            trace_id=trace_id,
                            operator_info={
                                'operator_code': operator_name,
                                'operator_name': operator_name,
                                'operator_version': operator_version
                            },
                            status='started',
                            duration_ms=0,
                            service_name="engine_operator_child"
                        )

                    result = loop.run_until_complete(run_func(inputs))
                finally:
                    loop.close()
            else:
                # 同步函数直接执行
                if redis_logger and redis_logger.enabled:
                    redis_logger.log_operator_execution(
                        trace_id=trace_id,
                        operator_info={
                            'operator_code': operator_name,
                            'operator_name': operator_name,
                            'operator_version': operator_version
                        },
                        status='started',
                        duration_ms=0,
                        service_name="engine_operator_child"
                    )

                result = run_func(inputs)

            # 13. 记录算子执行完成
            if redis_logger and redis_logger.enabled:
                execution_time = int((time.time() - start_time) * 1000)
                redis_logger.log_operator_execution(
                    trace_id=trace_id,
                    operator_info={
                        'operator_code': operator_name,
                        'operator_name': operator_name,
                        'operator_version': operator_version
                    },
                    status='success',
                    duration_ms=execution_time,
                    service_name="engine_operator_child"
                )

            # 14. 检查算子返回状态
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
            logger.debug(f"[PID:{pid}] 算子执行完成，耗时: {execution_time:.2f}秒")

            return result

        except Exception as e:
            execution_time = time.time() - start_time
            logger.error(f"[PID:{pid}] 算子执行异常，耗时: {execution_time:.2f}秒，错误: {e}")

            # 记录算子执行失败
            if redis_logger and redis_logger.enabled:
                redis_logger.log_operator_execution(
                    trace_id=trace_id,
                    operator_info={
                        'operator_code': operator_name,
                        'operator_name': operator_name,
                        'operator_version': operator_version
                    },
                    status='fail',
                    duration_ms=int(execution_time * 1000),
                    error=str(e),
                    service_name="engine_operator_child"
                )

            return {
                "error": str(e),
                "type": type(e).__name__,
                "traceback": tb.format_exc(),
                "execution_time": execution_time
            }
        finally:
            # 15. 恢复标准输出和错误
            sys.stdout = original_stdout
            sys.stderr = original_stderr

            # 16. 清理抑制的输出
            suppressed_text = suppressed_output.getvalue()
            if suppressed_text.strip():
                logger.debug(f"[PID:{pid}] 算子内部输出被抑制: {suppressed_text[:200]}...")

            # 17. 清理当前算子相关的模块缓存
            ProcessSandbox._cleanup_module_cache(operator_dir_str)

            # 18. 清理sys.path中的算子目录
            if operator_dir_str in sys.path:
                sys.path.remove(operator_dir_str)

            # 19. 清理importlib缓存
            importlib.invalidate_caches()

    @staticmethod
    def _find_run_function(module) -> Optional[Callable]:
        """在模块中查找run函数"""
        if hasattr(module, "run") and callable(module.run):
            return module.run
        elif "run" in module.__dict__ and callable(module.__dict__["run"]):
            return module.__dict__["run"]

        # 查找所有可调用对象
        for key, value in module.__dict__.items():
            if callable(value) and value.__name__ == "run":
                return value

        return None

    @classmethod
    async def shutdown(cls):
        """关闭进程池"""
        async with cls._pool_lock:
            if cls._process_pool:
                logger.info("关闭进程池...")
                cls._process_pool.close()
                cls._process_pool.join()
                cls._process_pool = None
                logger.info("进程池已关闭")

    @classmethod
    def set_pool_size(cls, size: int):
        """设置进程池大小"""
        pool_config = cls._get_pool_config()
        pool_size = pool_config['pool_size']
        if pool_size is not None:
            logger.info(f"进程池大小已从配置文件读取: {pool_size}")
        else:
            logger.error("进程池大小未在配置文件中设置")

    @classmethod
    def set_process_timeout(cls, timeout: int):
        """设置进程执行超时时间"""
        pool_config = cls._get_pool_config()
        process_timeout = pool_config['process_timeout']
        if process_timeout is not None:
            logger.info(f"进程执行超时时间已从配置文件读取: {process_timeout}秒")
        else:
            logger.error("进程执行超时时间未在配置文件中设置")