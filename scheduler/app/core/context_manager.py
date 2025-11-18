class ContextManager:
    def __init__(self, inputs):
        self.initial_inputs = inputs
        self.node_outputs = {}

    def _resolve_path(self, path: str):
        """
        支持三种形式：
        1) 全局输入：           messages
        2) 单节点 data：       n1_query_rewriter.data
        3) 节点下多级字段：     n1_query_rewriter.data.rewritten_query
        """
        parts = path.split(".")

        # 1. 节点输出路径：n1_query_rewriter.xxx
        if parts[0] in self.node_outputs:
            value = self.node_outputs[parts[0]]
            for p in parts[1:]:
                if isinstance(value, dict):
                    value = value.get(p)
                else:
                    return None
            return value

        # 2. 全局输入：messages / llm_service / vector_store 等
        return self.initial_inputs.get(path)

    def render_value(self, params: dict):
        """
        把形如 "${xxx}" 的字符串转换为真实值。
        """
        out = {}
        for k, v in params.items():
            if isinstance(v, str) and v.startswith("${") and v.endswith("}"):
                path = v[2:-1]
                out[k] = self._resolve_path(path)
            else:
                out[k] = v
        return out

    def set_node_output(self, nid, out):
        self.node_outputs[nid] = out

    def get_node_output(self, nid):
        return self.node_outputs.get(nid, {})
