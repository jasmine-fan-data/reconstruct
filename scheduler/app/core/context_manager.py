class ContextManager:
    """
    流程上下文管理器，存储全局初始输入和各节点的输出数据，
    支持根据模板变量渲染动态输入、获取节点输出等功能。
    """
    def __init__(self, inputs):
        self.initial_inputs = inputs      # 全局 inputs 字典
        self.node_outputs = {}            # 各节点运行结果 {"n1": {...}, "n2": {...}}

    def _resolve_path(self, path: str):
        """
        支持渲染三类路径：
        1) 全局输入：messages / query_rewriter / faq_retriever.index_config
        2) 单节点 data：n1_query_rewriter.data
        3) 节点下多级字段：n1_query_rewriter.data.rewritten_query
        """
        parts = path.split(".")

        # 1. 节点输出路径：n1_xxx.data.xxx
        if parts[0] in self.node_outputs:
            value = self.node_outputs.get(parts[0])
        else:
            # 2. 全局输入一级字段：messages / query_rewriter / faq_retriever
            value = self.initial_inputs.get(parts[0])

        # 下钻多级对象
        for p in parts[1:]:
            if isinstance(value, dict):
                value = value.get(p)
            else:
                # 不支持的类型则返回 None
                return None

        return value

    def render_value(self, params: dict):
        """
        把形如 "${xxx}" 的字符串转换为真实值，其他内容保持不变。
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
        """存储某个节点的运行结果"""
        self.node_outputs[nid] = out

    def get_node_output(self, nid):
        """获取某个节点的运行结果"""
        return self.node_outputs.get(nid, {})
