# -*- coding: utf-8 -*-
from __future__ import annotations

from pathlib import Path
from typing import Iterable

from .config import BuildConfig
from .utils import require_file


def iter_operator_dirs(operators_dir: Path) -> Iterable[Path]:
    require_file(operators_dir, "operators 目录")
    for child in operators_dir.iterdir():
        if child.is_dir() and (child / "operator.yml").exists():
            yield child
