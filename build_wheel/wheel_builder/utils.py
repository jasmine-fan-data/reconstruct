# -*- coding: utf-8 -*-

from __future__ import annotations

import os
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Iterable, List


_IGNORE_PATTERNS = (
    ".git", ".svn", ".hg",
    ".idea", ".vscode",
    ".DS_Store",
    "__pycache__", "*.pyc", "*.pyo", "*.pyd",
    ".venv", "venv", "env",
    "dist", "build",
    ".mypy_cache", ".pytest_cache", ".ruff_cache",
    "node_modules",
    "*.log",
)


def base_env() -> dict:
    env = os.environ.copy()
    env.setdefault("PIP_DISABLE_PIP_VERSION_CHECK", "1")
    env.setdefault("PYTHONWARNINGS", "ignore")
    env.setdefault("UV_LOG_LEVEL", "error")
    env.setdefault("PIP_NO_INPUT", "1")
    return env


def run(cmd: List[str], cwd: Path | None = None) -> None:
    print(f"[CMD] {' '.join(cmd)}")
    subprocess.check_call(cmd, cwd=str(cwd) if cwd else None, env=base_env())


def has_uv() -> bool:
    """检查是否有 uv 可用"""
    return shutil.which("uv") is not None


def has_pip() -> bool:
    """检查是否有 pip 可用"""
    try:
        import pip
        return True
    except ImportError:
        return False


def ensure_build_tools(use_uv: bool | None = None) -> None:
    """确保有 build 和 hatchling"""
    def has_mod(mod: str) -> bool:
        try:
            __import__(mod)
            return True
        except Exception:
            return False

    if has_mod("build") and has_mod("hatchling"):
        return

    # 根据 use_uv 参数决定使用哪个工具
    if use_uv is True and has_uv():
        print("[INFO] 使用 uv 安装 build 和 hatchling")
        run(["uv", "pip", "install", "-U", "build", "hatchling"])
    elif use_uv is False or (use_uv is None and not has_uv()):
        print("[INFO] 使用 pip 安装 build 和 hatchling")
        run([sys.executable, "-m", "pip", "install", "-U", "build", "hatchling"])
    elif use_uv is None and has_uv():
        print("[INFO] 使用 uv 安装 build 和 hatchling")
        run(["uv", "pip", "install", "-U", "build", "hatchling"])
    else:
        raise RuntimeError("未找到可用的包管理工具")


def read_text(path: Path) -> str:
    return path.read_text(encoding="utf-8")


def write_text(path: Path, content: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8")


def require_file(path: Path, desc: str) -> None:
    if not path.exists():
        raise RuntimeError(f"未找到 {desc}: {path}")


def copytree_filtered(src: Path, dst: Path) -> None:
    ignore = shutil.ignore_patterns(*_IGNORE_PATTERNS)
    shutil.copytree(src, dst, ignore=ignore)


def ensure_init_pkg(path: Path) -> None:
    if path.is_dir():
        init = path / "__init__.py"
        if not init.exists():
            write_text(init, "# auto-generated\n")


def copy_py_template(dst: Path, template: Path) -> None:
    require_file(template, "Python 模板文件")
    dst.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(template, dst)