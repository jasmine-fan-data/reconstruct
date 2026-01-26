# -*- coding: utf-8 -*-

from typing import Dict, Any
import time
import uuid

from ..utils.time_utils import TimeUtils
from ...models.schemas import OperatorExecuteResponseData
from ...models.base import ExecutionResult
from ...core.common.constants import ExecutionStatus


class ErrorResponseBuilder:
    @staticmethod
    def create_execute_error(
            trace_id: str = None,
            run_id: str = None,
            messages: list = None,
            template: Dict[str, Any] = None,
            flow_json: Dict[str, Any] = None,
            error_message: str = "流程执行失败"
    ):
        """创建统一的执行错误响应"""
        current_time = TimeUtils.get_formatted_time()
        error_output = ErrorResponseBuilder._build_unified_error_output(error_message)
        return ExecutionResult(
            run_id=run_id or TimeUtils.gen_run_id(),
            trace_id=trace_id or TimeUtils.gen_trace_id(),
            status="fail",
            start_time=current_time,
            end_time=current_time,
            latency_ms=0,
            messages=messages or [],
            output=error_output,
            logs=[],
            template=template,
            flow_json=flow_json
        )

    @staticmethod
    def create_operator_error(
            message: str = "Operator execution failed",
            trace_id: str = None,
            run_id: str = None,
            operator_code: str = None,
            operator_version: str = None,
            inputs: Dict[str, Any] = None
    ):
        """创建算子执行错误响应"""
        current_time = TimeUtils.get_formatted_time()

        return OperatorExecuteResponseData(
            run_id=run_id or TimeUtils.gen_run_id(),
            trace_id=trace_id or TimeUtils.gen_trace_id(),
            status=ExecutionStatus.FAIL,
            start_time=current_time,
            end_time=current_time,
            latency_ms=0,
            operator_code=operator_code or "unknown",
            operator_version=operator_version or "unknown",
            output={},
            inputs=inputs or {},
            logs=[],
            error=message
        )

    @staticmethod
    def _build_unified_error_output(error_message: str) -> Dict[str, Any]:
        """
        构建统一的错误输出格式，与正常执行结果保持一致

        Args:
            error_message: 原始错误信息

        Returns:
            统一格式的错误输出
        """
        friendly_error = ErrorResponseBuilder._format_error_message(error_message)

        return {
            "id": f"chatcmpl-error-{uuid.uuid4().hex[:8]}",
            "object": "chat.completion",
            "created": int(time.time()),
            "model": "system-error",
            "choices": [
                {
                    "index": 0,
                    "message": {
                        "role": "assistant",
                        "content": friendly_error,
                        "reference": []
                    },
                    "finish_reason": "stop"
                }
            ],
            "usage": {
                "prompt_tokens": 0,
                "completion_tokens": len(friendly_error),
                "total_tokens": len(friendly_error),
                "completion_tokens_details": {
                    "reasoning_tokens": 0
                }
            },
            "system_fingerprint": ""
        }

    @staticmethod
    def _format_error_message(error_message: str) -> str:
        """
        格式化错误信息，提供更清晰的错误提示

        Args:
            error_message: 原始错误信息

        Returns:
            格式化的友好错误信息
        """
        if "'flow_end'" in error_message or "flow_end" in error_message:
            return """流程执行失败，原因：路由条件不匹配或流程中断。
详细分析：
1. 意图分支选择失败：意图分类器返回的标签无法匹配到任何有效的分支路径
2. 条件表达式评估失败：路由条件中的表达式无法在当前上下文中正确解析或评估
3. 流程配置问题：流程图中可能存在未正确配置的连接关系 

建议检查编排流程配置的连线及条件。"""

        elif "路由" in error_message or "routing" in error_message.lower():
            return f"""流程路由失败：{error_message}
可能的原因：
1. 节点连接配置错误
2. 条件表达式语法错误
3. 上下文变量缺失

建议检查编排流程配置的连线及条件。"""

        elif "算子" in error_message or "operator" in error_message.lower():
            return f"""算子执行失败：{error_message}

可能的原因：
1. 算子代码错误
2. 输入参数配置不当
3. 依赖服务不可用

建议检查算子配置和执行日志。"""

        else:
            return f"""流程执行失败：{error_message}

可能的原因：
1. 系统内部错误
2. 配置问题
3. 外部依赖异常

建议联系系统管理员或查看详细日志获取更多信息。"""