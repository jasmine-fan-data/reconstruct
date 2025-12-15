# -*- coding: utf-8 -*-

from __future__ import annotations

import sys
from pathlib import Path
from typing import List

from .utils import ensure_uv, run


def install_to_target(target_dir: Path, requirements: List[str]) -> None:
    ensure_uv()
    target_dir.mkdir(parents=True, exist_ok=True)

    run([
        "uv", "pip", "install",
        "--no-compile",
        "--only-binary", ":all:",
        "--no-binary", "jieba",
        "--target", str(target_dir),
        *requirements,
    ])


def build_wheel(dist_dir: Path, project_dir: Path) -> None:
    dist_dir.mkdir(parents=True, exist_ok=True)
    run([sys.executable, "-m", "build", "--wheel", "--outdir", str(dist_dir)], cwd=project_dir)
