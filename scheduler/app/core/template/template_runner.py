# -*- coding: utf-8 -*-

import time
import json
from loguru import logger

from ..common.constants import NodeStatus
from ...models.base import NodeExecutionLog
from ..operator.operator_runner import OperatorRunner


class TemplateRunner:
    """模板运行器，负责执行模板中的节点"""

    def __init__(self, ctx, node_logs):
        self.ctx = ctx
        self.node_logs = node_logs
        self.operator_runner = OperatorRunner(ctx, node_logs)

    async def run(self, node):
        """异步执行模板节点"""
        log = None
        for l in self.node_logs:
            if isinstance(l, dict) and l.get("node_id") == node.id:
                log = l
                break
            elif hasattr(l, 'node_id') and l.node_id == node.id:
                log = l
                break

        if not log:
            operator_type = getattr(node, 'operators_type_name', None) or "unknown"
            operator_version = getattr(node, 'operator_version', None) or "default"
            operator_version_id = getattr(node, 'operator_version_id', None)
            package_file_hash = getattr(node, 'package_file_hash', None)

            log = NodeExecutionLog(
                node=node.name,
                node_id=node.id,
                operator_id=node.operator_id,
                operator_code=node.operator_code,
                operator_type=operator_type,
                operator_version=operator_version,
                operator_version_id=operator_version_id,
                package_file_hash=package_file_hash,
                status=NodeStatus.SKIPPED,
                latency_ms=0,
                error=None,
                inputs=None,
                output=None,
                start_time=None,
                end_time=None,
                is_final_output=False
            )
            self.node_logs.append(log)

        # 如果当前节点在跳过执行的节点ID集合中，则跳过执行
        if node.id in self.operator_runner.skip_operator_ids:
            logger.info(f"跳过执行节点：{node.name} ({node.id})，节点ID在skip_operator_ids集合中")
            if hasattr(log, 'status'):
                log.status = NodeStatus.SKIPPED
                log.output = {"skipped": True, "message": "node_skipped_by_config"}
                log.end_time = time.strftime("%Y-%m-%d %H:%M:%S", time.localtime())
            else:
                log["status"] = NodeStatus.SKIPPED
                log["output"] = {"skipped": True, "message": "node_skipped_by_config"}
                log["end_time"] = time.strftime("%Y-%m-%d %H:%M:%S", time.localtime())

            return {"current_node": node.id}

        logger.info(f"===== 执行节点：{node.name} ({node.id}) =====")
        logger.info(f"算子 ID: {node.operator_id}")
        logger.info(f"算子代码: {node.operator_code}")
        logger.info(f"算子版本: {node.operator_version or 'default'}")
        logger.info(f"发布路径: {node.published_path}")
        logger.info(f"包文件哈希: {getattr(node, 'package_file_hash', '未提供')}")
        logger.info(f"原始输入配置: {json.dumps(node.inputs, ensure_ascii=False, indent=2)}")

        # 获取trace_id
        trace_id = self._get_trace_id()

        # ===== 执行起止时间 =====
        start_time_str = time.strftime("%Y-%m-%d %H:%M:%S", time.localtime())
        if hasattr(log, 'start_time'):
            log.start_time = start_time_str
        else:
            log["start_time"] = start_time_str

        start = time.time()

        try:
            # 变量渲染：把 ${...} 替换成实际的上下文数据
            resolved = self.ctx.render_value(node.inputs)
            logger.info(f"解析后实际入参: {json.dumps(resolved, ensure_ascii=False, indent=2)}")
            if hasattr(log, 'inputs'):
                log.inputs = resolved
            else:
                log["inputs"] = resolved

            # 异步加载算子目录
            operator_dir = await self.operator_runner.load_operator(node)
            logger.info(f"加载算子目录完成，准备在进程沙箱中执行...")

            # 在进程沙箱中执行算子
            r = await self.operator_runner.run_operator(operator_dir, resolved)

            logger.info(f"算子执行完成，输出：{json.dumps(r, ensure_ascii=False, indent=2)}")

            # 检查算子返回结果中的状态码
            if isinstance(r, dict):
                if r.get('code') not in [200, None]:
                    error_msg = r.get('msg', '算子执行失败')
                    raise RuntimeError(f"算子执行失败: {error_msg}")

            # 输出结构检测
            if isinstance(r, dict) and "data" in r:
                try:
                    keys = list(r["data"].keys())
                except Exception:
                    keys = []
                logger.info(f"算子输出 data 字段 keys: {keys}")

            # 存储节点输出到上下文，供后续节点引用
            self.ctx.set_node_output(node.id, r)

            # 只有在没有异常且没有错误码时才标记为成功
            if hasattr(log, 'status'):
                log.status = NodeStatus.SUCCESS
                log.error = None
                log.output = r
            else:
                log["status"] = NodeStatus.SUCCESS
                log["error"] = None
                log["output"] = r

        except Exception as e:
            logger.error(f"节点执行失败：{node.name} ({node.id})")
            logger.error(f"异常类型: {type(e).__name__}")
            logger.error(f"异常信息: {e}")

            logger.error("节点上下文输出：")
            for k, v in self.ctx.node_outputs.items():
                try:
                    logger.error(f" {k}: {json.dumps(v, ensure_ascii=False, indent=2)}")
                except TypeError:
                    logger.error(f" {k}: {v}")

            if hasattr(log, 'status'):
                log.status = NodeStatus.FAIL
                log.error = str(e)
                if 'r' in locals() and r is not None:
                    log.output = r
            else:
                log["status"] = NodeStatus.FAIL
                log["error"] = str(e)
                if 'r' in locals() and r is not None:
                    log["output"] = r

        finally:
            duration = int((time.time() - start) * 1000)
            if hasattr(log, 'latency_ms'):
                log.latency_ms = duration
            else:
                log["latency_ms"] = duration

            end_time_str = time.strftime("%Y-%m-%d %H:%M:%S", time.localtime())
            if hasattr(log, 'end_time'):
                log.end_time = end_time_str
            else:
                log["end_time"] = end_time_str

            logger.info(f"节点执行耗时：{duration} ms")
            logger.info(f"节点状态：{log.status if hasattr(log, 'status') else log.get('status', 'unknown')}")
            logger.info(f"===== 节点结束：{node.name} ({node.id}) =====")

        return {"current_node": node.id}

    def _get_trace_id(self):
        """获取trace_id"""
        # 从ContextManager中获取
        if hasattr(self.ctx, 'trace_id'):
            return getattr(self.ctx, 'trace_id', 'unknown_trace_id')

        # 从TemplateExecutor中获取
        if hasattr(self.ctx, 'executor') and hasattr(self.ctx.executor, 'trace_id'):
            return self.ctx.executor.trace_id

        # 从其他可能的属性中获取
        for attr_name in ['_trace_id', 'run_trace_id', 'flow_trace_id']:
            if hasattr(self.ctx, attr_name):
                trace_id = getattr(self.ctx, attr_name)
                if trace_id:
                    return trace_id

        return 'unknown_trace_id'
