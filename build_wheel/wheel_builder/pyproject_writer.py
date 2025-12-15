# -*- coding: utf-8 -*-

from __future__ import annotations

from pathlib import Path

from .config import BuildConfig
from .templates import WheelTemplate
from .utils import read_text, require_file, write_text


def render_template(template_file: Path, version: str, placeholder: str) -> str:
    require_file(template_file, "pyproject 模板文件")
    content = read_text(template_file)
    if placeholder not in content:
        raise RuntimeError(f"模板文件缺少版本占位符 {placeholder}: {template_file}")
    return content.replace(placeholder, version)


def write_pyproject(cfg: BuildConfig, proj_dir: Path, template: WheelTemplate) -> None:
    content = render_template(template.template_file, cfg.version, cfg.version_placeholder)
    write_text(proj_dir / "pyproject.toml", content)
