# -*- coding: utf-8 -*-

from langgraph.graph import StateGraph, END
from .template_router import TemplateRouter
from .template_runner import TemplateRunner
from ...models.schemas import RouterConstants

import asyncio
from loguru import logger
from typing import TypedDict, List


class TemplateBuilder:
    def __init__(self, flow, ctx, logs, stream_callback=None):
        self.flow = flow
        self.ctx = ctx
        self.logs = logs
        self.stream_callback = stream_callback

    def build(self):
        # 定义状态结构
        class GraphState(TypedDict):
            """图的状态定义，支持并行执行"""
            # 当前正在执行的节点ID列表（用于并行执行）
            active_nodes: List[str]
            # 等待执行的节点ID列表（用于串行执行）
            pending_nodes: List[str]
            # 已完成的节点ID列表
            completed_nodes: List[str]
            # 是否应该停止执行
            should_stop: bool
            # 节点执行结果映射
            node_results: dict

        builder = StateGraph(GraphState)
        runner = TemplateRunner(self.ctx, self.logs, self.stream_callback)
        router = TemplateRouter(self.flow, self.ctx)

        # 添加节点处理函数
        async def process_node(state: GraphState) -> GraphState:
            """处理单个节点（用于串行执行）"""
            if not state["pending_nodes"]:
                return state

            node_id = state["pending_nodes"].pop(0)
            logger.info(f"处理节点: {node_id}")

            # 找到对应的节点对象
            node = next((n for n in self.flow.nodes if n.id == node_id), None)
            if not node:
                logger.error(f"未找到节点: {node_id}")
                return state

            # 执行节点
            await runner.run(node)

            # 更新状态
            new_state = state.copy()
            new_state["completed_nodes"] = state["completed_nodes"] + [node_id]

            # 获取当前节点的所有出边
            outgoing_edges = [e for e in self.flow.edges if e.source == node_id]

            # 根据路由决定下一个节点
            if not outgoing_edges:
                # 没有出边，结束流程
                new_state["pending_nodes"] = []
            else:
                # 获取下一个节点
                next_nodes = router.next_parallel(node_id, outgoing_edges)
                if RouterConstants.FLOW_END in next_nodes:
                    # 到达结束节点
                    new_state["pending_nodes"] = []
                else:
                    # 添加下一个节点到待执行列表
                    for next_node in next_nodes:
                        if (next_node not in new_state["pending_nodes"] and
                                next_node not in new_state["completed_nodes"]):
                            new_state["pending_nodes"].append(next_node)

            return new_state

        async def process_parallel_nodes(state: GraphState) -> GraphState:
            """处理并行节点"""
            if not state["active_nodes"]:
                return state

            logger.info(f"并行执行节点: {state['active_nodes']}")

            # 并行执行所有活跃节点
            tasks = []
            for node_id in state["active_nodes"]:
                # 找到对应的节点对象
                node = next((n for n in self.flow.nodes if n.id == node_id), None)
                if node:
                    # 创建异步任务
                    tasks.append(runner.run(node))

            # 等待所有节点完成
            if tasks:
                await asyncio.gather(*tasks, return_exceptions=True)

            # 更新状态
            new_state = state.copy()
            new_state["completed_nodes"] = state["completed_nodes"] + state["active_nodes"]
            new_state["active_nodes"] = []

            # 收集所有出边，确定下一个要执行的节点
            next_node_candidates = set()
            for node_id in state["active_nodes"]:
                outgoing_edges = [e for e in self.flow.edges if e.source == node_id]
                if outgoing_edges:
                    next_nodes = router.next_parallel(node_id, outgoing_edges)
                    for next_node in next_nodes:
                        if (next_node != RouterConstants.FLOW_END and
                                next_node not in new_state["completed_nodes"] and
                                next_node not in next_node_candidates):
                            next_node_candidates.add(next_node)

            # 确定下一个执行模式
            if not next_node_candidates:
                # 没有后续节点，结束流程
                new_state["pending_nodes"] = []
            elif len(next_node_candidates) == 1:
                # 只有一个后续节点，串行执行
                new_state["pending_nodes"] = list(next_node_candidates)
            else:
                # 多个后续节点，继续并行执行
                new_state["active_nodes"] = list(next_node_candidates)

            return new_state

        # 添加节点到图中
        builder.add_node("process_parallel_nodes", process_parallel_nodes)
        builder.add_node("process_node", process_node)

        # 设置条件路由
        def route_nodes(state: GraphState) -> str:
            """路由函数：决定下一步执行哪个节点"""
            if state.get("should_stop", False):
                return END

            # 如果还有活跃节点，继续并行处理
            if state.get("active_nodes"):
                return "process_parallel_nodes"

            # 如果还有待处理节点，串行处理
            if state.get("pending_nodes"):
                return "process_node"

            # 否则结束
            return END

        # 设置图的入口
        builder.set_entry_point("process_parallel_nodes")

        # 添加条件边
        builder.add_conditional_edges(
            "process_parallel_nodes",
            route_nodes,
            {
                "process_parallel_nodes": "process_parallel_nodes",
                "process_node": "process_node",
                END: END
            }
        )

        builder.add_conditional_edges(
            "process_node",
            route_nodes,
            {
                "process_parallel_nodes": "process_parallel_nodes",
                "process_node": "process_node",
                END: END
            }
        )

        # 编译图
        return builder.compile()

    def build_simple(self):
        """简单版本的构建器，用于向后兼容"""
        builder = StateGraph(dict)
        runner = TemplateRunner(self.ctx, self.logs, self.stream_callback)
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

        # 添加边 - 支持多出边并行执行
        for node in self.flow.nodes:
            # 收集从当前节点出发的所有目标节点
            edges_from_node = [e for e in self.flow.edges if e.source == node.id]

            if not edges_from_node:
                # 如果没有出边，连接到flow_end
                builder.add_conditional_edges(
                    node.id,
                    lambda s, nid=node.id: RouterConstants.FLOW_END,
                    {RouterConstants.FLOW_END: RouterConstants.FLOW_END}
                )
            else:
                # 获取所有可能的目标节点
                targets = {}
                for e in edges_from_node:
                    targets[e.target] = e.target

                # 添加条件边 - 返回第一个满足条件的目标节点
                builder.add_conditional_edges(
                    node.id,
                    lambda s, nid=node.id: router.next(nid),
                    targets
                )

        # 设置结束点
        builder.set_finish_point(RouterConstants.FLOW_END)
        return builder.compile()