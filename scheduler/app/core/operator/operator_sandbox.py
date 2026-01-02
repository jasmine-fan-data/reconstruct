# -*- coding: utf-8 -*-

import sys
import threading
import time
from pathlib import Path
from typing import Optional, Callable
from loguru import logger
import gc
import logging
import importlib.util
import importlib


class OperatorSandbox:
    """算子沙箱环境，确保每个算子在独立环境中运行"""

    # 线程本地存储，避免全局状态污染
    _thread_local = threading.local()

    # 全局锁，用于保护模块加载
    _module_load_lock = threading.RLock()

    @staticmethod
    def load_operator(operator_dir: Path) -> Callable:
        """在线程安全的沙箱环境中加载算子"""
        main_file = operator_dir / "main.py"
        if not main_file.exists():
            raise FileNotFoundError(f"main.py不存在: {main_file}")

        # 创建唯一的模块名（包含线程ID和时间戳）
        thread_id = threading.get_ident()
        timestamp = int(time.time() * 1000)
        module_name = f"operator_{operator_dir.name}_t{thread_id}_ts{timestamp}"

        # 使用线程本地存储备份状态
        if not hasattr(OperatorSandbox._thread_local, 'original_states'):
            OperatorSandbox._thread_local.original_states = []

        # 保存当前状态
        original_state = {
            'sys_modules': {k: v for k, v in sys.modules.items()},
            'sys_path': sys.path.copy(),
            'logging_handlers': {}
        }

        # 保存logging配置
        for name in logging.Logger.manager.loggerDict:
            log_obj = logging.getLogger(name)
            original_state['logging_handlers'][name] = log_obj.handlers.copy()

        OperatorSandbox._thread_local.original_states.append(original_state)

        try:
            with OperatorSandbox._module_load_lock:
                # 将算子目录添加到sys.path
                operator_dir_str = str(operator_dir)
                if operator_dir_str not in sys.path:
                    sys.path.insert(0, operator_dir_str)

                # 使用importlib安全加载模块
                spec = importlib.util.spec_from_file_location(
                    module_name,
                    str(main_file),
                    submodule_search_locations=[operator_dir_str]
                )

                if spec is None:
                    raise ImportError(f"无法为 {main_file} 创建模块spec")

                module = importlib.util.module_from_spec(spec)

                # 设置模块属性
                module.__dict__.update({
                    '__name__': module_name,
                    '__file__': str(main_file),
                    '__package__': operator_dir.name,
                    '__doc__': None,
                })

                # 配置线程局部的logging
                OperatorSandbox._setup_thread_local_logging()

                # 执行模块代码
                spec.loader.exec_module(module)

                # 查找run函数
                run_func = OperatorSandbox._find_run_function(module)
                if not run_func:
                    raise AttributeError(f"模块中没有run函数: {module_name}")

                # 包装run函数
                def wrapped_run(*args, **kwargs):
                    try:
                        result = run_func(*args, **kwargs)
                        return result
                    finally:
                        # 清理线程局部状态
                        if hasattr(OperatorSandbox._thread_local, 'original_states'):
                            OperatorSandbox._thread_local.original_states.pop()

                wrapped_run.__name__ = run_func.__name__
                wrapped_run.__module__ = module_name

                logger.info(f"沙箱环境加载算子成功: {operator_dir.name}")
                return wrapped_run

        except Exception as e:
            logger.error(f"沙箱环境加载算子失败: {operator_dir.name}, error: {e}")
            raise
        finally:
            # 恢复状态
            OperatorSandbox._restore_thread_local_state()

            # 清理模块引用
            if module_name in sys.modules:
                del sys.modules[module_name]

    @staticmethod
    def _setup_thread_local_logging():
        """为线程设置本地日志配置"""
        # 禁用除ERROR级别外的所有日志
        logging.getLogger().setLevel(logging.ERROR)

        # 清空所有日志处理器，避免重复输出
        for handler in logging.getLogger().handlers[:]:
            logging.getLogger().removeHandler(handler)

        # 为关键模块设置特定级别
        logging.getLogger('log').setLevel(logging.WARNING)
        logging.getLogger('parameter_normalizer').setLevel(logging.WARNING)
        logging.getLogger('result_formatter').setLevel(logging.WARNING)

        # 添加一个NullHandler防止"未找到处理器"的警告
        if not logging.getLogger().handlers:
            logging.getLogger().addHandler(logging.NullHandler())

    @staticmethod
    def _restore_thread_local_state():
        """恢复线程局部状态"""
        if hasattr(OperatorSandbox._thread_local, 'original_states') and OperatorSandbox._thread_local.original_states:
            original_state = OperatorSandbox._thread_local.original_states[-1]

            # 恢复sys.modules
            current_modules = set(sys.modules.keys())
            for module_name in current_modules:
                if module_name not in original_state['sys_modules']:
                    del sys.modules[module_name]

            # 恢复sys.path
            sys.path[:] = original_state['sys_path']

            # 恢复logging处理器
            for name, handlers in original_state['logging_handlers'].items():
                log_obj = logging.getLogger(name)
                # 清除当前处理器
                for handler in log_obj.handlers[:]:
                    log_obj.removeHandler(handler)
                # 恢复原始处理器
                for handler in handlers:
                    log_obj.addHandler(handler)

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
    def clear_cache(cls):
        """清除所有缓存"""
        # 清除线程局部状态
        if hasattr(cls._thread_local, 'original_states'):
            cls._thread_local.original_states.clear()

        # 强制垃圾回收
        gc.collect()
        logger.debug("沙箱环境缓存已清除")