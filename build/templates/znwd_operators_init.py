from __future__ import annotations

import os
import sys
import time
import shutil
import tempfile
import importlib.util
import importlib.resources as res
from pathlib import Path
from typing import Optional


try:
    import znwd_dependencies  # noqa: F401
except Exception:
    pass


def _default_cache_dir() -> Path:
    env = os.getenv("ZNWD_OPERATORS_CACHE_DIR")
    if env:
        return Path(env).expanduser().resolve()
    return (Path(tempfile.gettempdir()) / "znwd_operators_cache").resolve()


def _acquire_lock(lock_file: Path, timeout_sec: int = 60) -> None:
    lock_file.parent.mkdir(parents=True, exist_ok=True)
    start = time.time()
    while True:
        try:
            fd = os.open(str(lock_file), os.O_CREAT | os.O_EXCL | os.O_WRONLY)
            os.close(fd)
            return
        except FileExistsError:
            if time.time() - start > timeout_sec:
                raise TimeoutError(f"Acquire lock timeout: {lock_file}")
            time.sleep(0.1)


def _release_lock(lock_file: Path) -> None:
    try:
        lock_file.unlink(missing_ok=True)
    except Exception:
        pass


def _bundle_root() -> Path:
    # wheel 内：znwd_operators/operators/...
    return res.files(__package__) / "operators"


def _ensure_pkg_init(path: Path) -> None:
    if path.is_dir():
        init_py = path / "__init__.py"
        if not init_py.exists():
            init_py.write_text("# auto-generated for imports\n", encoding="utf-8")


def _copy_bundle_to(dst_ops_root: Path) -> None:
    dst_ops_root.mkdir(parents=True, exist_ok=True)
    base = _bundle_root()

    if not base.exists():
        raise FileNotFoundError(f"operators bundle dir not found in wheel: {base}")

    for item in base.iterdir():
        # 关键：只拷贝目录（算子目录），跳过 __init__.py 等文件
        if not item.is_dir():
            continue

        target = dst_ops_root / item.name
        if target.exists():
            shutil.rmtree(target, ignore_errors=True)

        shutil.copytree(item, target)

        # 保证 operators.<op_name> 可 import
        _ensure_pkg_init(target)

    _ensure_pkg_init(dst_ops_root)


def materialize(dest_dir: str | Path) -> Path:
    dest_dir = Path(dest_dir)
    out = dest_dir / "operators"
    _copy_bundle_to(out)
    return out


def get_ops_root() -> Path:
    cache_dir = _default_cache_dir()
    ops_root = cache_dir / "operators"
    lock = cache_dir / ".lock"

    if ops_root.exists():
        return ops_root

    _acquire_lock(lock)
    try:
        if ops_root.exists():
            return ops_root

        tmp_dir = cache_dir / f".tmp_{os.getpid()}"
        if tmp_dir.exists():
            shutil.rmtree(tmp_dir, ignore_errors=True)

        tmp_dir.mkdir(parents=True, exist_ok=True)
        tmp_ops_root = tmp_dir / "operators"
        _copy_bundle_to(tmp_ops_root)

        if ops_root.exists():
            shutil.rmtree(ops_root, ignore_errors=True)
        tmp_ops_root.replace(ops_root)

        shutil.rmtree(tmp_dir, ignore_errors=True)
        return ops_root
    finally:
        _release_lock(lock)


def _ensure_sys_path_for_operator(ops_root: Path, operator_dir: Path) -> None:
    # 让 `import operators.xxx` 生效：把 ops_root 的父目录塞进 sys.path
    parent_dir = ops_root.parent.resolve()
    parent_dir_str = str(parent_dir)
    if parent_dir_str not in sys.path:
        sys.path.insert(0, parent_dir_str)

    # 让 “算子目录同级文件 import log/response/core 等” 生效
    operator_dir_str = str(operator_dir.resolve())
    if operator_dir_str not in sys.path:
        sys.path.insert(0, operator_dir_str)


def load(operator_name: str, module_name: Optional[str] = None):
    ops_root = get_ops_root()

    operator_dir = (ops_root / operator_name).resolve()
    if not operator_dir.exists():
        raise FileNotFoundError(f"operator dir not found: {operator_dir}")

    _ensure_sys_path_for_operator(ops_root, operator_dir)

    main_py = operator_dir / "main.py"
    if not main_py.exists():
        raise FileNotFoundError(f"main.py not found: {main_py}")

    if not module_name:
        module_name = f"znwd_operator_{operator_name}_main"

    spec = importlib.util.spec_from_file_location(module_name, str(main_py))
    if spec is None or spec.loader is None:
        raise RuntimeError(f"Failed to load module spec: {main_py}")

    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def run(operator_name: str, payload: dict, module_name: Optional[str] = None) -> dict:
    mod = load(operator_name, module_name=module_name)
    fn = getattr(mod, "run", None)
    if fn is None:
        raise AttributeError(f"operator {operator_name} main.py has no run(payload)")
    return fn(payload)
