# -*- coding: utf-8 -*-

from ...models.base import NodeExecutionLog


class TemplateResultCollector:
    @staticmethod
    def collect(rid, tid, output_nodes, ctx, logs, start_time, end_time, original_messages, execution_status,
                latency_ms=None,
                template_info=None):
        if latency_ms is not None:
            total_latency_ms = latency_ms
        else:
            from datetime import datetime
            try:
                start_dt = datetime.strptime(start_time, "%Y-%m-d %H:%M:%S")
                end_dt = datetime.strptime(end_time, "%Y-%m-d %H:%M:%S")
                total_latency_ms = int((end_dt - start_dt).total_seconds() * 1000)
            except Exception:
                total_latency_ms = 0

        # 根据输出节点配置获取最终结果
        output = {}
        if output_nodes:
            # 获取最后一个输出节点的结果
            last_output_node = None

            # 先尝试获取实际的输出节点
            for node_id in output_nodes:
                node_output = ctx.get_node_output(node_id)
                if node_output and isinstance(node_output, dict):
                    # 检查是否有有效数据
                    if node_output.get("data") or node_output.get("skipped") is not True:
                        last_output_node = node_id

            # 如果找到有效的输出节点
            if last_output_node:
                node_output = ctx.get_node_output(last_output_node)

                # 直接使用节点的data字段作为输出
                if isinstance(node_output, dict) and "data" in node_output:
                    output = node_output["data"]
                else:
                    output = node_output

                # 添加节点信息到日志，便于调试
                for log in logs:
                    if isinstance(log, NodeExecutionLog) and log.node_id == last_output_node:
                        log.is_final_output = True
                        break
                    elif isinstance(log, dict) and log.get("node_id") == last_output_node:
                        if isinstance(log, dict):
                            log["is_final_output"] = True
                        break

        # 如果没有找到输出节点，尝试从所有节点中查找答案
        if not output:
            # 查找名称包含"answer"的节点
            answer_nodes = []
            for node_id, node_output in ctx.node_outputs.items():
                if node_output and isinstance(node_output, dict):
                    # 检查是否有有效数据
                    if node_output.get("data") or node_output.get("skipped") is not True:
                        # 查找节点名称包含"answer"的
                        for log in logs:
                            if isinstance(log, NodeExecutionLog) and log.node_id == node_id and "answer" in log.node.lower():
                                answer_nodes.append((node_id, node_output))
                                break
                            elif isinstance(log, dict) and log.get("node_id") == node_id and "answer" in log.get("node", "").lower():
                                answer_nodes.append((node_id, node_output))
                                break

            # 如果找到答案节点，使用最后一个
            if answer_nodes:
                last_node_id, last_node_output = answer_nodes[-1]
                if isinstance(last_node_output, dict) and "data" in last_node_output:
                    output = last_node_output["data"]
                else:
                    output = last_node_output

                # 标记为最终输出
                for log in logs:
                    if isinstance(log, NodeExecutionLog) and log.node_id == last_node_id:
                        log.is_final_output = True
                        break
                    elif isinstance(log, dict) and log.get("node_id") == last_node_id:
                        if isinstance(log, dict):
                            log["is_final_output"] = True
                        break

        # 转换日志为字典格式
        logs_dict = []
        for log in logs:
            if isinstance(log, NodeExecutionLog):
                logs_dict.append(log.dict())
            else:
                logs_dict.append(log)

        # 构建基础结果
        result = {
            "run_id": rid,
            "trace_id": tid,
            "status": execution_status,
            "start_time": start_time,
            "end_time": end_time,
            "latency_ms": total_latency_ms,
            "messages": original_messages,
            "output": output,
            "logs": logs_dict
        }

        # 添加模板信息
        if template_info:
            if "template" in template_info:
                result["template"] = template_info["template"]
            if "flow_json" in template_info:
                result["flow_json"] = template_info["flow_json"]

        return result