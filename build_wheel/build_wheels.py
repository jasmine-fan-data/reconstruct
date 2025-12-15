# -*- coding: utf-8 -*-

from __future__ import annotations

import shutil
import tempfile
from pathlib import Path

from wheel_builder.config import default_config
from wheel_builder.templates import load_templates
from wheel_builder.utils import ensure_build_tools
from wheel_builder.validator import validate_inputs
from wheel_builder.builders.dependencies_wheel import build_dependencies_wheel
from wheel_builder.builders.operators_wheel import build_operators_wheel
from wheel_builder.builders.scheduler_wheel import build_scheduler_wheel


def main() -> None:
    cfg = default_config(__file__, version="1.0.0")
    templates = load_templates(cfg)

    print(f"[INFO] ROOT = {cfg.root}")
    print(f"[INFO] VERSION = {cfg.version}")

    validate_inputs(cfg)
    ensure_build_tools()

    cfg.tmp_root.mkdir(parents=True, exist_ok=True)
    cfg.dist_dir.mkdir(parents=True, exist_ok=True)

    td = tempfile.mkdtemp(prefix="wheel_build_", dir=str(cfg.tmp_root))
    tmp = Path(td)

    try:
        build_dependencies_wheel(cfg, tmp, templates["znwd_dependencies"])
        build_operators_wheel(cfg, tmp, templates["znwd_operators"])
        build_scheduler_wheel(cfg, tmp, templates["znwd_scheduler"])
    finally:
        shutil.rmtree(td, ignore_errors=True)

    print("[OK] wheel 构建完成：")
    for w in sorted(cfg.dist_dir.glob("*.whl")):
        print("  -", w.name)


if __name__ == "__main__":
    main()
