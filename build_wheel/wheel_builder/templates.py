# -*- coding: utf-8 -*-

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from .config import BuildConfig


@dataclass(frozen=True)
class WheelTemplate:
    name: str
    template_file: Path


def load_templates(cfg: BuildConfig) -> dict[str, WheelTemplate]:
    return {
        "znwd_dependencies": WheelTemplate("znwd_dependencies", cfg.znwd_dependencies_toml),
        "znwd_operators": WheelTemplate("znwd_operators", cfg.znwd_operators_toml),
        "znwd_scheduler": WheelTemplate("znwd_scheduler", cfg.znwd_scheduler_toml),
    }
