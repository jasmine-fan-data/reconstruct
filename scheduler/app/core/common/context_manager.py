import json
import re


class ContextManager:
    """
    流程上下文管理器，存储全局初始输入和各节点的输出数据，
    支持根据模板变量渲染动态输入、获取节点输出等功能。
    """

    def __init__(self, messages, trace_id=None):
        self.initial_messages = messages
        self.node_outputs = {}
        self.trace_id = trace_id
        self.execution_context = {}

    def set_trace_id(self, trace_id):
        """设置 trace_id"""
        self.trace_id = trace_id
        return self

    def get_trace_id(self):
        """获取 trace_id"""
        return self.trace_id or 'unknown_trace_id'

    def get_initial_inputs(self):
        """兼容性方法，返回包含messages的字典"""
        return {"messages": self.initial_messages}

    def _resolve_path(self, path: str):
        """
        支持渲染三类路径：
        1) 全局消息：messages （直接返回messages列表）
        2) 单节点 data：n1_query_rewriter.data
        3) 节点下多级字段：n1_query_rewriter.data.rewritten_query
        """
        parts = path.split(".")

        # 1. 如果是 messages 直接返回
        if parts[0] == "messages":
            return self.initial_messages

        # 2. 节点输出路径：n1_xxx.data.xxx
        if parts[0] in self.node_outputs:
            value = self.node_outputs.get(parts[0])
        else:
            return None

        # 下钻多级对象
        for p in parts[1:]:
            if isinstance(value, dict):
                value = value.get(p)
            else:
                return None

        return value

    def render_value(self, params: dict):
        """
        渲染变量：
        - "${xxx}" 完整变量：转换为真实值（保留 list/dict 类型，如 messages）
        - "前缀 ${xxx} 后缀 ${yyy}"：替换为字符串，支持一个文本里引用多个变量
        """
        out = {}
        pattern = re.compile(r"\$\{([^}]+)\}")

        def stringify(value):
            if value is None:
                return ""
            # messages 这类 [{role, content}] 对话数组嵌入到 Prompt 文本里时，
            # 不要直接 json.dumps 成带大量转义符的 JSON；转成更适合 LLM 理解的对话文本。
            if isinstance(value, list) and all(isinstance(item, dict) and "role" in item and "content" in item for item in value):
                return "\n".join(f"{item.get('role')}: {item.get('content', '')}" for item in value)
            if isinstance(value, (dict, list)):
                return json.dumps(value, ensure_ascii=False)
            return str(value)

        for k, v in params.items():
            if isinstance(v, str):
                full_match = pattern.fullmatch(v)
                if full_match:
                    out[k] = self._resolve_path(full_match.group(1))
                elif "${" in v:
                    out[k] = pattern.sub(lambda m: stringify(self._resolve_path(m.group(1))), v)
                else:
                    out[k] = v
            else:
                out[k] = v
        return out

    def set_node_output(self, nid, out):
        """存储某个节点的运行结果"""
        self.node_outputs[nid] = out

    def get_node_output(self, nid):
        """获取某个节点的运行结果"""
        return self.node_outputs.get(nid, {})

    def set_execution_context(self, key, value):
        """设置执行上下文信息"""
        self.execution_context[key] = value
        return self

    def get_execution_context(self, key, default=None):
        """获取执行上下文信息"""
        return self.execution_context.get(key, default)

    def get_all_node_outputs(self):
        """获取所有节点输出"""
        return self.node_outputs