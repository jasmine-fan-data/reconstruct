# -*- coding: utf-8 -*-

import sys
import types
from pathlib import Path
from typing import Optional, Callable
from loguru import logger
import hashlib
import gc
import logging


class OperatorSandbox:
    """算子沙箱环境，确保每个算子在独立环境中运行"""

    @staticmethod
    def load_operator(operator_dir: Path) -> Callable:
        """在沙箱环境中加载算子"""
        main_file = operator_dir / "main.py"
        if not main_file.exists():
            raise FileNotFoundError(f"main.py不存在: {main_file}")

        # 创建唯一的模块名
        unique_id = hashlib.md5(str(operator_dir.resolve()).encode()).hexdigest()[:8]
        module_name = f"operator_{operator_dir.name}_{unique_id}"

        # 备份原始状态
        original_sys_modules = sys.modules.copy()
        original_sys_path = sys.path.copy()

        # 备份并配置logging
        original_logging_handlers = {}
        for name in logging.Logger.manager.loggerDict:
            log_obj = logging.getLogger(name)
            original_logging_handlers[name] = log_obj.handlers.copy()

        try:
            # 清空sys.modules中可能冲突的模块
            for module in list(sys.modules.keys()):
                if module.startswith(operator_dir.name) or module.startswith('operator_'):
                    sys.modules.pop(module, None)

            # 将算子目录添加到sys.path
            operator_dir_str = str(operator_dir)
            if operator_dir_str not in sys.path:
                sys.path.insert(0, operator_dir_str)

            # 读取算子代码
            with open(main_file, 'r', encoding='utf-8') as f:
                code = f.read()

            # 编译代码
            compiled_code = compile(code, str(main_file), 'exec')

            # 创建模块
            module = types.ModuleType(module_name)
            module.__file__ = str(main_file)
            module.__package__ = operator_dir.name

            # 设置基本属性
            module.__dict__.update({
                '__name__': module_name,
                '__file__': str(main_file),
                '__package__': operator_dir.name,
                '__doc__': None,
            })

            # 配置logging，防止算子内部重复配置日志
            OperatorSandbox._setup_logging_for_sandbox()

            # 执行代码
            exec(compiled_code, module.__dict__)

            # 查找run函数
            run_func = OperatorSandbox._find_run_function(module)
            if not run_func:
                raise AttributeError(f"模块中没有run函数: {module_name}")

            # 包装run函数以保持引用
            def wrapped_run(*args, **kwargs):
                return run_func(*args, **kwargs)

            wrapped_run.__name__ = run_func.__name__
            wrapped_run.__module__ = module_name

            logger.info(f"沙箱环境加载算子成功: {operator_dir.name}")
            return wrapped_run

        except Exception as e:
            logger.error(f"沙箱环境加载算子失败: {operator_dir.name}, error: {e}")
            raise
        finally:
            # 恢复sys.path
            sys.path = original_sys_path

            # 清理创建的模块
            if module_name in sys.modules:
                sys.modules.pop(module_name, None)

            # 恢复可能被覆盖的模块
            for key in list(sys.modules.keys()):
                if key not in original_sys_modules:
                    sys.modules.pop(key, None)

            # 恢复logging配置
            OperatorSandbox._restore_logging_handlers(original_logging_handlers)

    @staticmethod
    def _setup_logging_for_sandbox():
        """为沙箱环境设置日志配置，防止算子内部重复配置"""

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
    def _restore_logging_handlers(original_handlers):
        """恢复原始的logging处理器配置"""

        # 清除当前所有处理器
        for name in logging.Logger.manager.loggerDict:
            log_obj = logging.getLogger(name)
            for handler in log_obj.handlers[:]:
                log_obj.removeHandler(handler)

        # 恢复原始处理器
        for name, handlers in original_handlers.items():
            log_obj = logging.getLogger(name)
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
        gc.collect()
        logger.debug("沙箱环境缓存已清除")