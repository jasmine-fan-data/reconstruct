class ResultCollector:
    @staticmethod
    def collect(rid, tid, out, ctx, logs, start_time, end_time, original_input, execution_status, latency_ms=None,
                template_info=None):
        if latency_ms is not None:
            total_latency_ms = latency_ms
        else:
            from datetime import datetime
            try:
                start_dt = datetime.strptime(start_time, "%Y-%m-%d %H:%M:%S")
                end_dt = datetime.strptime(end_time, "%Y-%m-%d %H:%M:%S")
                total_latency_ms = int((end_dt - start_dt).total_seconds() * 1000)
            except Exception:
                total_latency_ms = 0

        # 构建基础结果
        result = {
            "run_id": rid,
            "trace_id": tid,
            "status": execution_status,
            "start_time": start_time,
            "end_time": end_time,
            "latency_ms": total_latency_ms,
            "input": original_input,
            "output": ctx.get_node_output(out),
            "logs": logs
        }

        # 添加模板信息
        if template_info:
            if "template" in template_info:
                result["template"] = template_info["template"]
            if "flow_json" in template_info:
                result["flow_json"] = template_info["flow_json"]
        return result