# -*- coding: utf-8 -*-

from __future__ import annotations

import sys
from pathlib import Path
from typing import List

from .utils import has_uv, run


def install_to_target(target_dir: Path, requirements: List[str], use_uv: bool | None = None) -> None:
    """安装依赖到目标目录"""
    target_dir.mkdir(parents=True, exist_ok=True)

    # 根据 use_uv 参数决定使用哪个工具
    if use_uv is True and has_uv():
        print(f"[INFO] 使用 uv 安装 {len(requirements)} 个依赖到 {target_dir}")
        run([
            "uv", "pip", "install",
            "--no-compile",
            "--only-binary", ":all:",
            "--no-binary", "jieba",
            "--target", str(target_dir),
            *requirements,
        ])
    elif use_uv is False or (use_uv is None and not has_uv()):
        print(f"[INFO] 使用 pip 安装 {len(requirements)} 个依赖到 {target_dir}")
        cmd = [
            sys.executable, "-m", "pip", "install",
            "--no-compile",
            "--target", str(target_dir),
        ]
        cmd.extend(requirements)
        run(cmd)

    elif use_uv is None and has_uv():
        print(f"[INFO] 使用 uv 安装 {len(requirements)} 个依赖到 {target_dir}")
        run([
            "uv", "pip", "install",
            "--no-compile",
            "--only-binary", ":all:",
            "--no-binary", "jieba",
            "--target", str(target_dir),
            *requirements,
        ])
    else:
        raise RuntimeError("未找到可用的包管理工具")


def build_wheel(dist_dir: Path, project_dir: Path) -> None:
    dist_dir.mkdir(parents=True, exist_ok=True)
    run([sys.executable, "-m", "build", "--wheel", "--outdir", str(dist_dir), "--no-isolation"], cwd=project_dir)