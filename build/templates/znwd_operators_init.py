from __future__ import annotations

from pathlib import Path
import shutil
import importlib.resources as res


def materialize(dest_dir: str | Path) -> Path:
    dest_dir = Path(dest_dir)
    out = dest_dir / "operators"
    out.mkdir(parents=True, exist_ok=True)

    base = res.files(__package__) / "bundle" / "operators"
    for item in base.iterdir():
        target = out / item.name
        if target.exists():
            shutil.rmtree(target)
        shutil.copytree(item, target)

    return out
