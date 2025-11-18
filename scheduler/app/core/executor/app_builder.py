from langgraph.graph import StateGraph
from .node_runner import NodeRunner
from .router import Router


class AppBuilder:
    def __init__(self, flow, ctx, logs):
        self.flow = flow
        self.ctx = ctx
        self.logs = logs

    def build(self):
        builder = StateGraph(dict)
        runner = NodeRunner(self.ctx, self.logs)
        router = Router(self.flow, self.ctx)
        for node in self.flow.nodes:
            async def fn(s, node=node): return await runner.run(node)
            builder.add_node(node.id, fn)
        builder.add_node("flow_end", lambda s: {"should_stop": True})
        builder.set_entry_point(self.flow.entry_node)
        for node in self.flow.nodes:
            builder.add_conditional_edges(
                node.id,
                lambda s, nid=node.id: router.next(nid),
                {e.target: e.target for e in self.flow.edges if e.source == node.id} | {"flow_end": "flow_end"}
            )
        builder.set_finish_point("flow_end")
        return builder.compile()
