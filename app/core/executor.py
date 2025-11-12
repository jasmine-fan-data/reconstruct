from __future__ import annotations

from typing import Dict, Any, List
from loguru import logger

from app.models.flow_schema import FlowJson
from app.core.context_manager import ContextManager
from app.core.db_client import get_db_client
from app.core.operator_caller import call_operator
from app.utils.id_utils import generate_run_id, ensure_trace_id
from app.utils.time_utils import now_ms


class DAGExecutor:
    def __init__(self, flow: FlowJson, inputs: Dict[str, Any], trace_id: str | None):
        self.flow = flow
        self.context_manager = ContextManager(inputs)
        self.trace_id = ensure_trace_id(trace_id)
        self.run_id = generate_run_id()
        self.db = get_db_client()
        self.logs: List[Dict[str, Any]] = []
        self.graph = self._build_graph()

    def _build_graph(self):
        edges_map: Dict[str, List[str]] = {}
        indegree: Dict[str, int] = {n.id: 0 for n in self.flow.nodes}
        for e in self.flow.edges:
            edges_map.setdefault(e.source, []).append(e.target)
            indegree[e.target] = indegree.get(e.target, 0) + 1
        return {"edges": edges_map, "indegree": indegree}

    def _topological_sort(self) -> List[str]:
        indegree = dict(self.graph["indegree"])
        edges = self.graph["edges"]
        queue: List[str] = []
        if indegree.get(self.flow.entry_node, 0) == 0:
            queue.append(self.flow.entry_node)
        visited: List[str] = []

        while queue:
            node_id = queue.pop(0)
            visited.append(node_id)
            for nxt in edges.get(node_id, []):
                indegree[nxt] -= 1
                if indegree[nxt] == 0:
                    queue.append(nxt)
        return visited

    async def execute(self, template_id: int, template_version_id: int) -> Dict[str, Any]:
        node_map = {n.id: n for n in self.flow.nodes}
        order = self._topological_sort()
        logger.info(
            "start execute dag, run_id=%s, trace_id=%s, order=%s",
            self.run_id,
            self.trace_id,
            order,
        )

        final_status = "success"
        for node_id in order:
            node = node_map[node_id]
            operator = self.db.get_operator(node.operator_id)
            resolved_inputs = self.context_manager.render_value(node.inputs)

            start_ms = now_ms()
            status = "success"
            output: Dict[str, Any] = {}
            try:
                output = await call_operator(
                    endpoint=operator["endpoint"],
                    inputs=resolved_inputs,
                    timeout_ms=int(operator.get("timeout_ms", 10000)),
                    retry_times=int(operator.get("retry_times", 0)),
                )
                self.context_manager.update(output)
            except Exception as e:
                status = "fail"
                final_status = "fail"
                output = {"error": str(e)}
                logger.error(
                    "node execute failed, run_id=%s, node_id=%s, err=%r",
                    self.run_id,
                    node_id,
                    e,
                )

            latency_ms = now_ms() - start_ms
            self.db.log_operator_call(
                run_id=self.run_id,
                node_id=node_id,
                operator_id=node.operator_id,
                status=status,
                latency_ms=latency_ms,
                input_data=resolved_inputs,
                output_data=output,
                trace_id=self.trace_id,
            )
            self.logs.append(
                {
                    "node": node.name,
                    "node_id": node_id,
                    "operator_id": node.operator_id,
                    "status": status,
                    "latency_ms": latency_ms,
                }
            )
            if status != "success":
                break

        context_data = self.context_manager.data
        self.db.log_run_summary(
            run_id=self.run_id,
            trace_id=self.trace_id,
            template_id=template_id,
            template_version_id=template_version_id,
            status=final_status,
            logs=self.logs,
            output_context=context_data,
        )
        logger.info(
            "finish dag, run_id=%s, trace_id=%s, status=%s",
            self.run_id,
            self.trace_id,
            final_status,
        )
        return {
            "run_id": self.run_id,
            "trace_id": self.trace_id,
            "output": context_data,
            "logs": self.logs,
        }
