# -*- coding: utf-8 -*-

from __future__ import annotations

from .config import BuildConfig
from .templates import load_templates
from .utils import require_file


def validate_inputs(cfg: BuildConfig) -> None:
    require_file(cfg.root_pyproject, "根 pyproject.toml")
    require_file(cfg.operators_dir, "operators 目录")
    require_file(cfg.scheduler_dir, "scheduler 目录")

    require_file(cfg.template_dir, "templates 目录")

    templates = load_templates(cfg)
    for t in templates.values():
        require_file(t.template_file, f"{t.name} 的 pyproject 模板文件")

    require_file(cfg.site_customize_tpl, "vendor_sitecustomize.py")
    require_file(cfg.vendor_init_tpl, "vendor_init.py")
    require_file(cfg.operators_init_tpl, "znwd_operators_init.py")
