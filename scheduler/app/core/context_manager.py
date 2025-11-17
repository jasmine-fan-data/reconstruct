from __future__ import annotations
from typing import Dict, Any, List, Union


class ContextManager:
    """
    支持变量语法：
        ${query}
        ${messages[0].content}
        ${some_node_output.some_field}
    """

    def __init__(self, inputs: Dict[str, Any]):
        self.initial_inputs = inputs
        self.node_outputs: Dict[str, Dict[str, Any]] = {}

    # ---------------------------
    #  变量解析主入口
    # ---------------------------
    def render_value(self, params: Dict[str, Any]) -> Dict[str, Any]:
        def resolve(v):
            if isinstance(v, str) and v.startswith("${") and v.endswith("}"):
                path = v[2:-1]

                # 优先从 node outputs 查
                out = self._resolve_path_in_outputs(path)
                if out is not None:
                    return out

                # 再从 initial inputs 查
                out = self._resolve_path(self.initial_inputs, path)
                if out is not None:
                    return out

                return None

            return v

        return {k: resolve(v) for k, v in params.items()}

    # ---------------------------
    #  解析 messages[0].content
    # ---------------------------
    def _resolve_path(self, root: Any, path: str) -> Any:
        parts = self._parse_path(path)

        cur = root
        for p in parts:
            if isinstance(p, int):
                if not isinstance(cur, list) or p >= len(cur):
                    return None
                cur = cur[p]
            else:
                if not isinstance(cur, dict) or p not in cur:
                    return None
                cur = cur[p]

        return cur

    # ---------------------------
    #  在 node_outputs 里解析路径
    #  兼容算子统一返回 {"code","msg/message","data":{...}} 的结构：
    #  优先在 data 里找，再退回整个结果里找。
    # ---------------------------
    def _resolve_path_in_outputs(self, path: str) -> Any:
        for _, output in self.node_outputs.items():
            # 1) 优先在 data 里找（算子业务输出）
            if isinstance(output, dict) and "data" in output and isinstance(output["data"], dict):
                out = self._resolve_path(output["data"], path)
                if out is not None:
                    return out

            # 2) 兼容旧算子：如果没有 data，就直接在整个输出里找
            out = self._resolve_path(output, path)
            if out is not None:
                return out

        return None

    # ---------------------------
    #  解析路径 "messages[0].content" → ["messages", 0, "content"]
    # ---------------------------
    def _parse_path(self, path: str) -> List[Union[str, int]]:
        parts: List[Union[str, int]] = []
        buf = ""

        i = 0
        while i < len(path):
            if path[i] == "[":
                # 处理数组下标
                if buf:
                    parts.append(buf)
                    buf = ""
                j = path.find("]", i)
                index = int(path[i + 1:j])
                parts.append(index)
                i = j + 1
            elif path[i] == ".":
                if buf:
                    parts.append(buf)
                    buf = ""
                i += 1
            else:
                buf += path[i]
                i += 1

        if buf:
            parts.append(buf)

        return parts

    # ---------------------------
    #  存 node 输出
    # ---------------------------
    def set_node_output(self, node_id: str, output: Dict[str, Any]):
        self.node_outputs[node_id] = output

    # ---------------------------
    #  获取 node 输出
    # ---------------------------
    def get_node_output(self, node_id: str) -> Dict[str, Any]:
        return self.node_outputs.get(node_id, {})
