# -*- coding: utf-8 -*-

from langgraph.graph import StateGraph
from .template_router import TemplateRouter
from .template_runner import TemplateRunner
from ...models.schemas import RouterConstants


class TemplateBuilder:
    def __init__(self, flow, ctx, logs):
        self.flow = flow
        self.ctx = ctx
        self.logs = logs

    def build(self):
        builder = StateGraph(dict)
        runner = TemplateRunner(self.ctx, self.logs)
        router = TemplateRouter(self.flow, self.ctx)

        # 添加所有节点
        for node in self.flow.nodes:
            async def fn(s, node=node):
                return await runner.run(node)

            builder.add_node(node.id, fn)

        # 添加结束节点
        builder.add_node(RouterConstants.FLOW_END, lambda s: {"should_stop": True})

        # 设置入口节点
        for entry_node in self.flow.entry_node:
            builder.set_entry_point(entry_node)

        # 添加边
        for node in self.flow.nodes:
            # 收集从当前节点出发的所有目标节点
            targets = {}
            for e in self.flow.edges:
                if e.source == node.id:
                    targets[e.target] = e.target

            # 如果没有出边，连接到flow_end
            if not targets:
                targets[RouterConstants.FLOW_END] = RouterConstants.FLOW_END

            builder.add_conditional_edges(
                node.id,
                lambda s, nid=node.id: router.next(nid),
                targets
            )

        # 设置结束点
        builder.set_finish_point(RouterConstants.FLOW_END)
        return builder.compile()