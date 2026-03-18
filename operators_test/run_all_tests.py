"""批量测试脚本

此脚本会读取 `operators_test/config.json`，并为每一个 `enabled=true` 的算子运行 pytest。

用法

```
# 运行全部已启用算子（包括耗时测试，除非手动排除）
uv run python operators_test/run_all_tests.py

# 日常快速运行（跳过真实LLM调用的慢测试）
uv run python operators_test/run_all_tests.py -m "not slow"

# 只运行单个算子（pytest 参数可透传；当显式指定路径时，仅运行你指定的路径）
uv run python operators_test/run_all_tests.py operators_test/entity_normalizer_1_0_0 -m "not slow"
```
"""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

from operators_test.utils import enabled_operator_test_dirs


def main(argv: list[str]) -> int:
    repo_root = Path(__file__).resolve().parents[1]
    default_test_paths = [str(p) for p in enabled_operator_test_dirs(repo_root)]
    for p in default_test_paths:
        if not Path(p).exists():
            print(f"Test directory not found: {p}", file=sys.stderr)
            return 3

    # If user provides explicit paths (non-flag args), run only those paths.
    extra_args = argv[1:]
    explicit_paths: list[str] = []
    for a in extra_args:
        if not a or a.startswith("-"):
            continue
        # Only treat as a pytest target if it exists as a path (relative to repo_root or absolute).
        if Path(a).exists() or (repo_root / a).exists():
            explicit_paths.append(a)

    if explicit_paths:
        pytest_targets = explicit_paths
        passthrough_args = [a for a in extra_args if a not in set(explicit_paths)]
    else:
        pytest_targets = default_test_paths
        passthrough_args = extra_args

    cmd = ["uv", "run", "pytest", *pytest_targets, "-v"]
    if passthrough_args:
        cmd.extend(passthrough_args)

    print("Running:", " ".join(cmd))
    completed = subprocess.run(cmd, cwd=str(repo_root))
    return int(completed.returncode)


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))

