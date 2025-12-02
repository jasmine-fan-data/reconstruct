from __future__ import annotations

import importlib
import sys
import os
import shutil
from pathlib import Path
from typing import Dict, Any, Callable, Optional
from loguru import logger

from .operator_cache import OperatorCacheManager
from .operator_registry import DynamicOperatorRegistry

# 全局变量跟踪已加载的算子路径
_loaded_operator_paths = set()

# 当前请求的动态注册表实例
_current_registry: Optional[DynamicOperatorRegistry] = None


def set_current_registry(registry: DynamicOperatorRegistry):
    """设置当前请求的动态注册表"""
    global _current_registry
    _current_registry = registry
    logger.info(f"设置动态算子注册表，包含 {len(registry.get_all_operators())} 个算子")


def safe_rmtree(path: Path):
    """
    安全删除目录或符号链接，跨平台兼容
    """
    if not path.exists():
        return

    try:
        # 检查是否是符号链接或目录连接
        if path.is_symlink():
            path.unlink()  # 删除符号链接
            return

        if os.name == 'nt':  # Windows
            # 检查是否是目录连接（junction）
            import subprocess
            try:
                result = subprocess.run(
                    ['cmd', '/c', 'fsutil', 'reparsepoint', 'query', str(path)],
                    capture_output=True, text=True, creationflags=subprocess.CREATE_NO_WINDOW
                )
                if result.returncode == 0:
                    # 是重解析点（junction），使用 rmdir
                    subprocess.run(['cmd', '/c', 'rmdir', str(path)],
                                   shell=True, creationflags=subprocess.CREATE_NO_WINDOW)
                    return
            except:
                pass

        # 普通目录，使用 rmtree
        shutil.rmtree(path)

    except Exception as e:
        logger.warning(f"删除目录失败 {path}: {e}")
        # 重试：强制删除
        try:
            if os.name == 'nt':
                # Windows: 使用 rd /s /q 命令
                subprocess.run(['cmd', '/c', 'rd', '/s', '/q', str(path)],
                               shell=True, creationflags=subprocess.CREATE_NO_WINDOW)
            else:
                # Unix: 使用 rm -rf 命令
                subprocess.run(['rm', '-rf', str(path)])
        except Exception as e2:
            logger.error(f"强制删除失败 {path}: {e2}")


def create_operator_symlink(operator_dir: Path, operator_type: str, operator_id: str):
    """
    创建符号链接，使得 operators/{operator_type} 指向实际的算子目录
    """
    try:
        # 获取算子缓存目录的父目录
        cache_manager = OperatorCacheManager()
        cache_parent = cache_manager.cache_dir.parent

        # 创建 operators 符号链接目录
        operators_link_dir = cache_parent / "operators"
        operators_link_dir.mkdir(parents=True, exist_ok=True)

        # 创建算子类型符号链接
        operator_type_link = operators_link_dir / operator_type

        # 安全删除已存在的符号链接或文件
        if operator_type_link.exists():
            safe_rmtree(operator_type_link)

        # 创建符号链接或目录引用
        if os.name == 'nt':  # Windows
            try:
                # 尝试创建符号链接（需要开发者模式或管理员权限）
                if hasattr(os, "symlink"):
                    os.symlink(str(operator_dir), str(operator_type_link), target_is_directory=True)
                    logger.debug(f"Windows: 创建符号链接 {operator_type} -> {operator_dir}")
                else:
                    # 旧版本Windows没有os.symlink，使用目录连接
                    import _winapi
                    _winapi.CreateJunction(str(operator_dir), str(operator_type_link))
                    logger.debug(f"Windows: 创建目录连接 {operator_type} -> {operator_dir}")
            except (OSError, AttributeError, ImportError) as e:
                logger.warning(f"创建符号链接失败，使用目录复制: {e}")
                # 回退：复制整个目录
                shutil.copytree(operator_dir, operator_type_link)
                logger.debug(f"Windows: 复制目录 {operator_type} -> {operator_dir}")
        else:  # Unix-like systems
            # Unix系统创建符号链接
            operator_type_link.symlink_to(operator_dir, target_is_directory=True)
            logger.debug(f"Unix: 创建符号链接 {operator_type} -> {operator_dir}")

        # 将符号链接目录添加到 Python 路径
        if str(operators_link_dir) not in sys.path:
            sys.path.insert(0, str(operators_link_dir))
            logger.debug(f"添加符号链接路径到sys.path: {operators_link_dir}")

        return operators_link_dir

    except Exception as e:
        logger.error(f"创建符号链接失败: {e}")
        return None


def cleanup_operator_symlink(operator_type: str):
    """清理符号链接"""
    try:
        cache_manager = OperatorCacheManager()
        cache_parent = cache_manager.cache_dir.parent
        operators_link_dir = cache_parent / "operators"
        operator_type_link = operators_link_dir / operator_type

        if operator_type_link.exists():
            safe_rmtree(operator_type_link)
            logger.debug(f"清理符号链接: {operator_type}")

        # 如果 operators 目录为空，删除它
        if operators_link_dir.exists():
            try:
                # 检查目录是否为空
                if not any(operators_link_dir.iterdir()):
                    operators_link_dir.rmdir()
                    if str(operators_link_dir) in sys.path:
                        sys.path.remove(str(operators_link_dir))
                    logger.debug(f"清理空目录: {operators_link_dir}")
            except OSError as e:
                # 目录可能不为空或有权限问题
                logger.debug(f"无法删除目录 {operators_link_dir}: {e}")

    except Exception as e:
        logger.warning(f"清理符号链接失败: {e}")


def load_operator(operator_id: str) -> Callable[[Dict[str, Any]], Dict[str, Any]]:
    """加载算子函数（带缓存机制）"""
    if _current_registry is None:
        raise RuntimeError("动态算子注册表未初始化")

    # 根据算子ID获取算子类型
    operator_type = _current_registry.get_operator_type_by_id(operator_id)
    if not operator_type:
        raise ValueError(f"operator_id {operator_id} 不在动态注册表中")

    # 获取算子入口信息
    entry = _current_registry.get_operator_entry_by_type(operator_type)
    if not entry:
        raise ValueError(f"算子类型 {operator_type} 没有配置入口函数")

    # 获取算子发布路径
    published_path = _current_registry.get_published_path_by_type(operator_type)
    if not published_path:
        raise ValueError(f"算子类型 {operator_type} 没有配置发布路径")

    # 从 published_path 中提取算子名称（去掉.zip后缀）
    operator_name = published_path.split("/")[-1].replace(".zip", "")
    zip_name = published_path.split("/")[-1]

    logger.info(f"加载算子: id={operator_id}, type={operator_type}, published_path={published_path}")

    # 获取算子路径（带缓存机制）
    cache_manager = OperatorCacheManager()
    operator_dir = cache_manager.get_operator_path_by_name(operator_name, zip_name, published_path)

    if operator_dir is None:
        raise RuntimeError(f"无法获取算子目录: {operator_type}")

    module_name, func_name = entry.split(":")

    # 创建符号链接
    operators_link_dir = create_operator_symlink(operator_dir, operator_type, operator_id)

    # 准备系统路径
    operator_path = _prepare_sys_path(operator_dir, operator_name)

    logger.info(f"加载算子: id={operator_id}, type={operator_type}, dir={operator_dir}")

    try:
        # 配置算子日志
        _configure_operator_logging()

        # 动态加载模块 - 使用绝对路径导入
        sys.path.insert(0, str(operator_dir))

        # 清除与当前算子相关的模块缓存
        _clear_operator_module_cache(operator_type)

        # 重新导入模块以确保最新代码
        if module_name in sys.modules:
            del sys.modules[module_name]

        module = importlib.import_module(module_name)
        module = importlib.reload(module)

    except Exception as e:
        logger.error(f"导入模块失败 {module_name}: {e}")
        # 清理模块缓存后重试
        importlib.invalidate_caches()
        if module_name in sys.modules:
            del sys.modules[module_name]
        module = importlib.import_module(module_name)
    finally:
        # 清理
        if str(operator_dir) in sys.path:
            sys.path.remove(str(operator_dir))
        cleanup_operator_symlink(operator_type)

    func = getattr(module, func_name, None)
    if func is None:
        raise RuntimeError(f"找不到入口函数: {entry}")

    return func


def _clear_operator_module_cache(operator_type: str):
    """清除与当前算子相关的模块缓存"""
    modules_to_remove = []
    operator_prefix = f"operators.{operator_type}"

    for module_name in list(sys.modules.keys()):
        if module_name.startswith(operator_prefix):
            modules_to_remove.append(module_name)

    for module_name in modules_to_remove:
        del sys.modules[module_name]

    if modules_to_remove:
        logger.debug(f"清除模块缓存: {len(modules_to_remove)} 个模块")


def _prepare_sys_path(operator_dir: Path, operator_name: str) -> str:
    """准备系统路径，返回算子路径"""
    operator_path = str(operator_dir.resolve())

    # 移除旧的算子路径
    _remove_old_operator_paths(operator_name)

    # 添加新路径
    if operator_path not in sys.path:
        sys.path.insert(0, operator_path)
        _loaded_operator_paths.add(operator_path)
        importlib.invalidate_caches()
        logger.debug(f"添加算子路径: {operator_path}")

    return operator_path


def _remove_old_operator_paths(current_operator: str):
    """移除旧的算子路径，保留当前算子路径"""
    paths_to_remove = []
    for p in list(sys.path):
        if "operators" in p and p in _loaded_operator_paths:
            if current_operator not in p:
                sys.path.remove(p)
                _loaded_operator_paths.discard(p)
                paths_to_remove.append(p)

    if paths_to_remove:
        logger.debug(f"移除旧算子路径: {paths_to_remove}")


def _configure_operator_logging():
    """配置算子日志"""
    import logging
    for handler in logging.root.handlers[:]:
        logging.root.removeHandler(handler)
    logging.basicConfig(level=logging.WARNING)


def get_operator_id_by_type(operator_type: str) -> str:
    """根据算子类型获取算子ID"""
    if _current_registry is None:
        raise RuntimeError("动态算子注册表未初始化")

    operator_id = _current_registry.get_operator_id_by_type(operator_type)
    if not operator_id:
        raise ValueError(f"算子类型 {operator_type} 不在动态注册表中")
    return operator_id


def get_skip_operator_ids_by_types(operator_types: set) -> set:
    """根据算子类型集合获取对应的算子ID集合"""
    if _current_registry is None:
        raise RuntimeError("动态算子注册表未初始化")

    skip_operator_ids = set()

    for operator_type in operator_types:
        operator_id = _current_registry.get_operator_id_by_type(operator_type)
        if operator_id:
            skip_operator_ids.add(operator_id)

    return skip_operator_ids


def get_current_registry() -> Optional[DynamicOperatorRegistry]:
    """获取当前动态注册表"""
    return _current_registry