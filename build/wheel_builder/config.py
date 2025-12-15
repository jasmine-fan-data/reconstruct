# -*- coding: utf-8 -*-
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path


_VERSION_PLACEHOLDER = "__VERSION__"


@dataclass(frozen=True)
class BuildConfig:
    # Project roots
    root: Path
    root_pyproject: Path
    operators_dir: Path
    scheduler_dir: Path

    # Build output
    dist_dir: Path
    tmp_root: Path

    # Version
    version: str

    # Template dir
    script_dir: Path
    template_dir: Path

    # Python templates
    site_customize_tpl: Path
    vendor_init_tpl: Path
    operators_init_tpl: Path

    # Toml templates
    znwd_dependencies_toml: Path
    znwd_operators_toml: Path
    znwd_scheduler_toml: Path

    @property
    def version_placeholder(self) -> str:
        return _VERSION_PLACEHOLDER


def default_config(script_file: str, version: str = "1.0.0") -> BuildConfig:
    script_dir = Path(script_file).resolve().parent
    root = Path(script_file).resolve().parents[1]
    template_dir = script_dir / "templates"

    tmp_root = root / ".build_tmp"
    dist_dir = tmp_root / "wheelhouse"

    return BuildConfig(
        root=root,
        root_pyproject=root / "pyproject.toml",
        operators_dir=root / "operators_mock",
        scheduler_dir=root / "scheduler",
        dist_dir=dist_dir,
        tmp_root=tmp_root,
        version=version,
        script_dir=script_dir,
        template_dir=template_dir,
        site_customize_tpl=template_dir / "vendor_sitecustomize.py",
        vendor_init_tpl=template_dir / "vendor_init.py",
        operators_init_tpl=template_dir / "znwd_operators_init.py",
        znwd_dependencies_toml=template_dir / "znwd_dependencies.toml",
        znwd_operators_toml=template_dir / "znwd_operators.toml",
        znwd_scheduler_toml=template_dir / "znwd_scheduler.toml",
    )
