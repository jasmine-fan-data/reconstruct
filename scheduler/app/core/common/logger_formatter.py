# -*- coding: utf-8 -*-

import json
from typing import Dict, Optional
from ..utils.time_utils import TimeUtils


class LogFormatter:
    """日志格式化器"""

    @staticmethod
    def format_node_log(
            node_id: str,
            node_name: str,
            operator_code: str,
            status: str,
            latency_ms: int,
            error: Optional[str] = None,
            inputs: Optional[Dict] = None,
            output: Optional[Dict] = None
    ) -> str:
        """格式化节点日志"""
        log_data = {
            "timestamp": TimeUtils.get_formatted_time_iso(),
            "node_id": node_id,
            "node_name": node_name,
            "operator_code": operator_code,
            "status": status,
            "latency_ms": latency_ms
        }

        if error:
            log_data["error"] = error

        if inputs:
            log_data["inputs"] = inputs

        if output:
            if isinstance(output, dict) and "data" in output:
                log_data["output_type"] = "data_object"
                log_data["output_keys"] = list(output["data"].keys()) if isinstance(output["data"], dict) else []
            else:
                log_data["output_type"] = type(output).__name__

        return json.dumps(log_data, ensure_ascii=False)

    @staticmethod
    def format_execution_summary(
            run_id: str,
            trace_id: str,
            status: str,
            start_time: str,
            end_time: str,
            latency_ms: int,
            node_count: int,
            success_count: int,
            fail_count: int
    ) -> str:
        """格式化执行摘要"""
        return json.dumps({
            "timestamp": TimeUtils.get_formatted_time_iso(),
            "run_id": run_id,
            "trace_id": trace_id,
            "status": status,
            "start_time": start_time,
            "end_time": end_time,
            "latency_ms": latency_ms,
            "node_count": node_count,
            "success_count": success_count,
            "fail_count": fail_count,
            "success_rate": f"{(success_count / node_count * 100):.1f}%" if node_count > 0 else "0%"
        }, ensure_ascii=False)

    @staticmethod
    def format_cache_event(
            operator_code: str,
            version: str,
            event: str,
            cache_key: str,
            details: Optional[Dict] = None
    ) -> str:
        """格式化缓存事件"""
        log_data = {
            "timestamp": TimeUtils.get_formatted_time_iso(),
            "operator_code": operator_code,
            "version": version,
            "event": event,
            "cache_key": cache_key
        }

        if details:
            log_data.update(details)

        return json.dumps(log_data, ensure_ascii=False)