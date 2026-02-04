# -*- coding: utf-8 -*-

from __future__ import annotations

import sys
from typing import List

from .config import BuildConfig
from .utils import read_text, require_file


def read_root_dependencies(cfg: BuildConfig) -> List[str]:
    require_file(cfg.root_pyproject, "根 pyproject.toml")

    if sys.version_info >= (3, 11):
        import tomllib  # type: ignore
        data = tomllib.loads(read_text(cfg.root_pyproject))
    else:
        import tomli  # type: ignore
        data = tomli.loads(read_text(cfg.root_pyproject))

    deps = data.get("project", {}).get("dependencies")
    if not isinstance(deps, list) or not deps:
        raise RuntimeError("根 pyproject.toml 中未找到 [project].dependencies")
    return [str(x) for x in deps]
