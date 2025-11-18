from loguru import logger
from types import SimpleNamespace


def _dict_to_ns(d):
    """
    把 dict 转成支持点号访问的对象。
    例如 data.intent_label 等价于 data['intent_label']。
    """
    if not isinstance(d, dict):
        return d
    return SimpleNamespace(**{k: _dict_to_ns(v) for k, v in d.items()})


def eval_condition(cond, ctx, node_id):
    output = ctx.get_node_output(node_id)
    raw_data = output.get("data", {})

    data = _dict_to_ns(raw_data)

    try:
        result = eval(cond, {}, {"data": data})
        logger.info(f"[路由判断] condition={cond} → {result}")
        return result
    except Exception as e:
        logger.warning(f"路由条件解析失败: {cond}, {e}")
        return False


class Router:
    def __init__(self, flow, ctx):
        self.flow = flow
        self.ctx = ctx

    def next(self, current):
        edges = [e for e in self.flow.edges if e.source == current]
        logger.info(f"[路由] 当前节点: {current}, 出边数量: {len(edges)}")

        if not edges:
            logger.info("[路由] 无出边 → flow_end")
            return "flow_end"

        for e in edges:
            if not e.condition:
                logger.info(f"[路由] 无条件 → 选择 {e.target}")
                return e.target
            if eval_condition(e.condition, self.ctx, current):
                logger.info(f"[路由] 条件满足 → 选择 {e.target}")
                return e.target

        logger.info("[路由] 所有条件均不满足 → flow_end")
        return "flow_end"
