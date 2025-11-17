from __future__ import annotations
from typing import Dict, Any
import re


class ContextManager:
    """简单的运行时上下文与模板渲染。

    支持语法示例：
      {{user_query}}
      {{rewritten_query}}
      {{n1.some_field}}
    """

    def __init__(self, initial: Dict[str, Any] | None = None) -> None:
        self.data: Dict[str, Any] = dict(initial) if initial else {}

    def get(self, key: str, default=None):
        return self.data.get(key, default)

    def update(self, new_data: Dict[str, Any]):
        if not new_data:
            return
        self.data.update(new_data)

    def render_value(self, value: Any) -> Any:
        if isinstance(value, str):
            return self._render_template(value)
        if isinstance(value, dict):
            return {k: self.render_value(v) for k, v in value.items()}
        if isinstance(value, list):
            return [self.render_value(v) for v in value]
        return value

    def _render_template(self, s: str) -> str:
        pattern = r"\{\{([^}]+)\}\}"

        def replace(match):
            expr = match.group(1).strip()
            parts = expr.split(".")
            cur: Any = self.data
            for p in parts:
                if isinstance(cur, dict):
                    cur = cur.get(p)
                else:
                    cur = getattr(cur, p, None)
                if cur is None:
                    break
            return "" if cur is None else str(cur)

        return re.sub(pattern, replace, s)
