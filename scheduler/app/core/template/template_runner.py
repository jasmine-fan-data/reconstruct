# -*- coding: utf-8 -*-

import time
import json
from loguru import logger

from ..common.constants import NodeStatus
from ...models.base import NodeExecutionLog
from ..operator.operator_runner import OperatorRunner
from ..common.config_accessor import ConfigAccessor
from ..common.retry_timeout_handler import RetryTimeoutHandler
from ..operator.operator_cache import OperatorCacheManager
from ..utils.time_utils import TimeUtils
from .code_executor import CodeExecutor
from .llm_stream_executor import LlmStreamExecutor


class TemplateRunner:
    """模板运行器，负责执行模板中的节点"""

    def __init__(self, ctx, node_logs, stream_callback=None):
        self.ctx = ctx
        self.node_logs = node_logs
        self.stream_callback = stream_callback
        self.operator_runner = OperatorRunner(ctx, node_logs)
        self.config_accessor = ConfigAccessor()
        self.retry_handler = RetryTimeoutHandler(self.config_accessor)

    async def run(self, node):
        """异步执行模板节点，支持重试和超时"""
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

            # 优先使用节点的配置，如果节点没有配置，再从log中获取
            max_retries = node.max_retries
            timeout_ms = node.timeout_ms
            retry_interval_ms = node.retry_interval_ms if hasattr(node, 'retry_interval_ms') else None

            log = NodeExecutionLog(
                node=node.name,
                node_id=node.id,
                operator_id=node.operator_id,
                operator_code=node.operator_code,
                operator_type=operator_type,
                operator_version=operator_version,
                operator_version_id=operator_version_id,
                package_file_hash=package_file_hash,
                max_retries=max_retries,
                timeout_ms=timeout_ms,
                retry_interval_ms=retry_interval_ms,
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
                log.end_time = TimeUtils.get_formatted_time()
                log.start_time = TimeUtils.get_formatted_time()
            else:
                log["status"] = NodeStatus.SKIPPED
                log["output"] = {"skipped": True, "message": "node_skipped_by_config"}
                log["end_time"] = TimeUtils.get_formatted_time()
                log["start_time"] = TimeUtils.get_formatted_time()

            # 触发流式回调
            await self._trigger_stream_callback(log)
            return {"node_id": node.id}

        logger.info(f"===== 执行节点：{node.name} ({node.id}) =====")
        logger.info(f"算子 ID: {node.operator_id}")
        logger.info(f"算子代码: {node.operator_code}")
        logger.info(f"算子版本: {node.operator_version or 'default'}")
        logger.info(f"发布路径: {node.published_path}")
        logger.info(f"包文件哈希: {getattr(node, 'package_file_hash', '未提供')}")

        # 节点配置优先级最高
        max_retries_val = node.max_retries if node.max_retries is not None else (
            log.max_retries if hasattr(log, 'max_retries') else log.get('max_retries')
        )
        timeout_ms_val = node.timeout_ms if node.timeout_ms is not None else (
            log.timeout_ms if hasattr(log, 'timeout_ms') else log.get('timeout_ms')
        )
        retry_interval_ms_val = (
            node.retry_interval_ms if hasattr(node, 'retry_interval_ms') and node.retry_interval_ms is not None else (
                log.retry_interval_ms if hasattr(log, 'retry_interval_ms') else log.get('retry_interval_ms')
            )
        )

        logger.info(
            f"重试配置 - 节点配置: max_retries={max_retries_val}, timeout_ms={timeout_ms_val}ms, retry_interval_ms={retry_interval_ms_val}ms")
        logger.info(f"原始输入配置: {json.dumps(node.inputs, ensure_ascii=False, indent=2)}")

        # 获取trace_id
        trace_id = self._get_trace_id()

        # ===== 执行起止时间 =====
        start_time_str = TimeUtils.get_formatted_time()
        if hasattr(log, 'start_time'):
            log.start_time = start_time_str
        else:
            log["start_time"] = start_time_str

        start = time.time()

        # 获取缓存管理器实例
        cache_manager = OperatorCacheManager()
        operator_dir = None

        try:
            # 变量渲染：把 ${...} 替换成实际的上下文数据
            resolved = self.ctx.render_value(node.inputs)
            logger.info(f"解析后实际入参: {json.dumps(resolved, ensure_ascii=False, indent=2)}")
            if hasattr(log, 'inputs'):
                log.inputs = resolved
            else:
                log["inputs"] = resolved

            # 节点路由：优先按 operator_code 识别内置节点（最可靠，与序列化路径无关），
            # 其次按 node_type 字段。避免上游 manager/前端任意一环丢失 node_type 字段时回退到 operator 加载。
            raw_node_type = getattr(node, 'node_type', None)
            raw_operator_code = getattr(node, 'operator_code', None)
            logger.info(
                f"节点路由判定 - id={node.id}, node_type={raw_node_type!r}, "
                f"operator_code={raw_operator_code!r}"
            )

            BUILTIN_CODES = ("code", "llm_stream")
            if raw_operator_code in BUILTIN_CODES:
                node_type = raw_operator_code
                if raw_node_type and raw_node_type != raw_operator_code:
                    logger.warning(
                        f"节点 {node.id}: node_type={raw_node_type!r} 与 operator_code={raw_operator_code!r} "
                        f"不一致，按 operator_code 路由为内置节点"
                    )
            elif raw_node_type in BUILTIN_CODES:
                node_type = raw_node_type
            else:
                node_type = (raw_node_type or 'operator')

            if node_type == "code":
                logger.info(f"检测到代码节点: {node.id}，执行内联代码")

                code_str = resolved.get("code")
                if not code_str:
                    raise ValueError("代码节点必须提供 'code' 字段")

                timeout_sec = (timeout_ms_val or 30000) / 1000.0
                upstream_outputs = self.ctx.node_outputs.copy()

                code_result = await CodeExecutor.execute(
                    code=code_str,
                    context=resolved,
                    upstream=upstream_outputs,
                    timeout_seconds=timeout_sec
                )

                logger.info(f"代码节点执行成功: {node.id}")

                self.ctx.set_node_output(node.id, code_result)

                if hasattr(log, 'status'):
                    log.status = NodeStatus.SUCCESS
                    log.error = None
                    log.output = code_result
                else:
                    log["status"] = NodeStatus.SUCCESS
                    log["error"] = None
                    log["output"] = code_result

                # 跳过后面的算子加载与执行流程，直接进入 finally
                return {"node_id": node.id}

            # 大模型流式输出节点分支（内置，与 operators/ 无关）
            if node_type == "llm_stream":
                logger.info(f"检测到大模型流式节点: {node.id}，开始流式调用")

                chunk_index = {"i": 0}

                async def _chunk_cb(delta: str):
                    if not self.stream_callback:
                        return
                    try:
                        await self.stream_callback({
                            "type": "llm_chunk",
                            "node_id": node.id,
                            "node": node.name,
                            "delta": delta,
                            "index": chunk_index["i"],
                        })
                    except Exception as cb_err:
                        logger.error(f"llm_chunk 推送失败: {cb_err}")
                    chunk_index["i"] += 1

                # 起始事件
                if self.stream_callback:
                    try:
                        await self.stream_callback({
                            "type": "llm_chunk_start",
                            "node_id": node.id,
                            "node": node.name,
                        })
                    except Exception as cb_err:
                        logger.error(f"llm_chunk_start 推送失败: {cb_err}")

                timeout_sec = (timeout_ms_val or 60000) / 1000.0

                try:
                    llm_result = await LlmStreamExecutor.execute(
                        inputs=resolved,
                        chunk_callback=_chunk_cb,
                        timeout_seconds=timeout_sec,
                    )
                finally:
                    if self.stream_callback:
                        try:
                            finish_reason = None
                            if isinstance(locals().get("llm_result"), dict):
                                finish_reason = (llm_result.get("data") or {}).get("finish_reason")
                            await self.stream_callback({
                                "type": "llm_chunk_end",
                                "node_id": node.id,
                                "node": node.name,
                                "finish_reason": finish_reason,
                            })
                        except Exception as cb_err:
                            logger.error(f"llm_chunk_end 推送失败: {cb_err}")

                logger.info(f"大模型流式节点执行成功: {node.id}")

                self.ctx.set_node_output(node.id, llm_result)

                if hasattr(log, 'status'):
                    log.status = NodeStatus.SUCCESS
                    log.error = None
                    log.output = llm_result
                else:
                    log["status"] = NodeStatus.SUCCESS
                    log["error"] = None
                    log["output"] = llm_result

                return {"node_id": node.id}

            # 异步加载算子目录
            operator_dir = await self.operator_runner.load_operator(node)
            logger.info(f"加载算子目录完成，准备在进程沙箱中执行...")

            # 创建执行函数
            async def execute_operator():
                return await self.operator_runner.run_operator(operator_dir, resolved)

            # 使用重试和超时处理器执行算子
            retry_result = await self.retry_handler.execute_with_retry_timeout(
                func=execute_operator,
                node_id=node.id,
                node_name=node.name,
                max_retries=max_retries_val,
                timeout_ms=timeout_ms_val,
                retry_interval_ms=retry_interval_ms_val
            )

            # 处理执行结果
            if retry_result["success"]:
                r = retry_result["result"]
                logger.info(f"算子执行完成，输出：{json.dumps(r, ensure_ascii=False, indent=2)}")

                # 检查算子返回结果中的状态码
                node_status = NodeStatus.SUCCESS
                if isinstance(r, dict):
                    code = r.get('code')
                    if code not in [200, 206, None]:
                        error_msg = r.get('msg', '算子执行失败')
                        raise RuntimeError(f"算子执行失败: {error_msg}")
                    elif code == 206:
                        # 记录有风险的执行
                        node_status = NodeStatus.RISK
                        risk_message = r.get('msg', '算子执行有风险')
                        logger.warning(f"节点执行有风险: {node.name} ({node.id}) - {risk_message}")

                # 输出结构检测
                if isinstance(r, dict) and "data" in r:
                    try:
                        keys = list(r["data"].keys())
                    except Exception:
                        keys = []
                    logger.info(f"算子输出 data 字段 keys: {keys}")

                # 存储节点输出到上下文，供后续节点引用
                self.ctx.set_node_output(node.id, r)

                # 更新节点状态
                if hasattr(log, 'status'):
                    log.status = node_status
                    log.error = None
                    log.output = r
                    log.retry_count = retry_result["retry_count"]
                    log.timeout_count = retry_result["timeout_count"]
                else:
                    log["status"] = node_status
                    log["error"] = None
                    log["output"] = r
                    log["retry_count"] = retry_result["retry_count"]
                    log["timeout_count"] = retry_result["timeout_count"]

            else:
                # 执行失败
                error_msg = retry_result["error"]
                if retry_result["timeout"]:
                    error_msg = f"执行超时: {error_msg}"
                else:
                    error_msg = f"执行失败: {error_msg}"

                raise RuntimeError(error_msg)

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
                # 记录重试信息
                if 'retry_result' in locals():
                    log.retry_count = retry_result.get("retry_count", 0)
                    log.timeout_count = retry_result.get("timeout_count", 0)
            else:
                log["status"] = NodeStatus.FAIL
                log["error"] = str(e)
                if 'r' in locals() and r is not None:
                    log["output"] = r
                if 'retry_result' in locals():
                    log["retry_count"] = retry_result.get("retry_count", 0)
                    log["timeout_count"] = retry_result.get("timeout_count", 0)

        finally:
            duration = int((time.time() - start) * 1000)
            if hasattr(log, 'latency_ms'):
                log.latency_ms = duration
            else:
                log["latency_ms"] = duration

            end_time_str = TimeUtils.get_formatted_time()
            if hasattr(log, 'end_time'):
                log.end_time = end_time_str
            else:
                log["end_time"] = end_time_str

            # 记录执行统计
            retry_count = getattr(log, 'retry_count', 0) if hasattr(log, 'retry_count') else log.get("retry_count", 0)
            timeout_count = getattr(log, 'timeout_count', 0) if hasattr(log, 'timeout_count') else log.get(
                "timeout_count", 0)

            logger.info(f"节点执行耗时：{duration} ms")
            logger.info(f"节点状态：{log.status if hasattr(log, 'status') else log.get('status', 'unknown')}")
            logger.info(f"重试次数：{retry_count}")
            logger.info(f"超时次数：{timeout_count}")
            logger.info(f"===== 节点结束：{node.name} ({node.id}) =====")

            # 释放临时算子目录（如果缓存禁用）
            if operator_dir:
                await cache_manager.release_operator_path(operator_dir)

            # 触发流式回调
            await self._trigger_stream_callback(log)

        # 返回节点执行结果
        return {"node_id": node.id}

    def _get_trace_id(self):
        """获取trace_id"""
        if hasattr(self.ctx, 'executor') and hasattr(self.ctx.executor, 'trace_id'):
            return self.ctx.executor.trace_id
        return 'unknown_trace_id'

    async def _trigger_stream_callback(self, log):
        """触发流式回调，将日志推送到客户端"""
        if self.stream_callback:
            try:
                if hasattr(log, 'dict'):
                    log_data = log.dict()
                else:
                    log_data = log
                await self.stream_callback(log_data)
            except Exception as e:
                logger.error(f"流式回调执行失败: {e}")