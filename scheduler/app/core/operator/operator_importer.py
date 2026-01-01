# -*- coding: utf-8 -*-

from pathlib import Path
from loguru import logger
import logging
from .operator_sandbox import OperatorSandbox


class OperatorImporter:
    """算子导入器，处理算子模块的导入问题"""

    @staticmethod
    def import_operator(operator_dir: Path):
        """使用沙箱环境加载算子模块并返回run函数"""
        logger.info(f"导入算子: {operator_dir.name}")

        try:
            # 临时关闭算子内部的logging输出
            original_level = logging.getLogger().level
            logging.getLogger().setLevel(logging.ERROR)

            result = OperatorSandbox.load_operator(operator_dir)

            # 恢复原始日志级别
            logging.getLogger().setLevel(original_level)
            return result

        except ImportError:
            raise ImportError(f"无法导入算子: {operator_dir.name}")

    @staticmethod
    def _import_as_package(operator_dir: Path):
        """将算子目录作为Python包导入"""
        import importlib
        import sys

        # 备份原始路径
        original_sys_path = sys.path.copy()

        try:
            # 确保算子目录的父目录在sys.path中
            parent_dir = str(operator_dir.parent)
            if parent_dir not in sys.path:
                sys.path.insert(0, parent_dir)

            # 检查是否有__init__.py，如果没有则创建一个临时文件
            init_file = operator_dir / "__init__.py"
            if not init_file.exists():
                with open(init_file, 'w', encoding='utf-8') as f:
                    f.write("# Auto-generated for package import\n")
                    f.write("from .main import run\n")
                    f.write("__all__ = ['run']\n")

            # 导入包中的main模块
            package_name = operator_dir.name
            try:
                main_module = importlib.import_module(f"{package_name}.main")
            except ImportError:
                # 清除缓存后重试
                if f"{package_name}.main" in sys.modules:
                    del sys.modules[f"{package_name}.main"]
                if package_name in sys.modules:
                    del sys.modules[package_name]
                main_module = importlib.import_module(f"{package_name}.main")

            if hasattr(main_module, "run"):
                return main_module.run
            else:
                raise AttributeError(f"包中没有run函数")
        finally:
            # 恢复sys.path
            sys.path = original_sys_path

    @staticmethod
    def _import_as_module(operator_dir: Path):
        """将算子目录作为一个模块导入"""
        import importlib.util
        import sys

        main_file = operator_dir / "main.py"
        if not main_file.exists():
            raise FileNotFoundError(f"main.py不存在: {main_file}")

        # 备份原始路径
        original_sys_path = sys.path.copy()

        try:
            # 创建唯一的模块名
            import uuid
            module_name = f"operator_{operator_dir.name}_{uuid.uuid4().hex[:8]}"

            # 创建spec并导入
            spec = importlib.util.spec_from_file_location(
                module_name,
                main_file,
                submodule_search_locations=[str(operator_dir)]
            )
            if spec is None:
                raise ImportError(f"无法创建模块spec")

            module = importlib.util.module_from_spec(spec)

            # 设置必要的属性以支持相对导入
            module.__package__ = operator_dir.name
            module.__name__ = module_name

            # 执行模块
            spec.loader.exec_module(module)

            # 注册模块
            sys.modules[module_name] = module

            # 获取run函数
            if hasattr(module, "run"):
                return module.run
            else:
                # 尝试从模块字典中查找
                if "run" in module.__dict__:
                    return module.__dict__["run"]
                raise AttributeError(f"模块中没有run函数")
        finally:
            # 恢复sys.path
            sys.path = original_sys_path

    @staticmethod
    def _import_with_exec(operator_dir: Path):
        """使用exec直接执行main.py"""
        import sys
        import types

        main_file = operator_dir / "main.py"
        if not main_file.exists():
            raise FileNotFoundError(f"main.py不存在: {main_file}")

        # 备份原始路径
        original_sys_path = sys.path.copy()

        try:
            # 读取代码
            with open(main_file, 'r', encoding='utf-8') as f:
                code = f.read()

            # 创建一个模块对象
            module = types.ModuleType(f"operator_{operator_dir.name}_exec")
            module.__file__ = str(main_file)
            module.__package__ = operator_dir.name

            # 设置sys.path以支持相对导入
            if str(operator_dir) not in sys.path:
                sys.path.insert(0, str(operator_dir))

            exec(code, module.__dict__)

            # 查找run函数
            if hasattr(module, "run"):
                return module.run
            elif "run" in module.__dict__:
                return module.__dict__["run"]
            else:
                # 在模块的全局字典中查找
                for key, value in module.__dict__.items():
                    if callable(value) and value.__name__ == "run":
                        return value
                raise AttributeError(f"模块中没有run函数")
        finally:
            # 恢复sys.path
            sys.path = original_sys_path