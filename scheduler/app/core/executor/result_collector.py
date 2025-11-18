class ResultCollector:
    @staticmethod
    def collect(rid, tid, out, ctx, logs):
        return {
            "run_id": rid, "trace_id": tid,
            "output": ctx.get_node_output(out),
            "logs": logs,
            "success": all(l["status"] != "fail" for l in logs)
        }
