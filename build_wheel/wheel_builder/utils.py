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


def ensure_uv() -> None:
    if not shutil.which("uv"):
        raise RuntimeError("未找到 uv，请先安装 uv")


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


def ensure_build_tools() -> None:
    def has_mod(mod: str) -> bool:
        try:
            __import__(mod)
            return True
        except Exception:
            return False

    if has_mod("build") and has_mod("hatchling"):
        return

    uv = shutil.which("uv")
    if uv:
        run(["uv", "pip", "install", "-U", "build", "hatchling"])
        if has_mod("build") and has_mod("hatchling"):
            return

    run([sys.executable, "-m", "pip", "install", "-U", "build", "hatchling"])
