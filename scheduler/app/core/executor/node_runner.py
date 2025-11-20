import time
import json
import sys
import io
from loguru import logger
from ...core.operator_loader import load_operator


class NodeRunner:
    def __init__(self, ctx, node_logs):
        self.ctx = ctx
        self.node_logs = node_logs
        # 可选：从 ctx 中读取需要跳过执行的算子 ID（用于流式等特殊模式）
        skip_ids = getattr(ctx, "skip_operator_ids", None)
        self.skip_operator_ids = set(skip_ids) if skip_ids else set()

    async def run(self, node):
        # 找到当前节点对应的日志对象
        log = next(l for l in self.node_logs if l["node_id"] == node.id)

        logger.info(f"===== 执行节点：{node.name} ({node.id}) =====")
        logger.info(f"算子 ID: {node.operator_id}")
        logger.info(f"原始输入配置: {json.dumps(node.inputs, ensure_ascii=False, indent=2)}")

        # ===== 执行起止时间 =====
        log["start_time"] = time.strftime("%Y-%m-%d %H:%M:%S", time.localtime())
        log["end_time"] = None

        log["status"] = "executing"
        start = time.time()

        try:
            # 变量渲染：把 ${...} 替换成实际的上下文数据
            resolved = self.ctx.render_value(node.inputs)
            logger.info(f"解析后实际入参: {json.dumps(resolved, ensure_ascii=False, indent=2)}")

            # 日志里的 inputs 字段，记录的就是"算子真正收到的完整入参"
            log["inputs"] = resolved

            # 在某些模式下（例如答案聚合流式输出），可以选择跳过部分算子，
            if self.skip_operator_ids and node.operator_id in self.skip_operator_ids:
                logger.info(
                    f"当前算子 {node.operator_id} 已配置为跳过执行，由外层流程单独处理。"
                )
                # 仍然占位一份输出，避免后续通过 ctx.get_node_output 访问时报错
                skipped_output = {"skipped": True}
                self.ctx.set_node_output(node.id, skipped_output)

                log["status"] = "success"
                log["error"] = None
                log["output"] = skipped_output

                # ===== 设置结束时间 =====
                log["end_time"] = time.strftime("%Y-%m-%d %H:%M:%S", time.localtime())

                return {"current_node": node.id}

            operator = load_operator(node.operator_id)
            logger.info("调用算子执行...")

            # 临时重定向标准输出，避免算子内部日志重复打印
            original_stdout = sys.stdout
            original_stderr = sys.stderr
            suppressed_output = io.StringIO()

            try:
                sys.stdout = suppressed_output
                sys.stderr = suppressed_output

                r = operator(resolved)
                if hasattr(r, "__await__"):
                    r = await r

            finally:
                # 恢复标准输出
                sys.stdout = original_stdout
                sys.stderr = original_stderr

                # 如果有需要，可以记录被抑制的输出（用于调试）
                suppressed_text = suppressed_output.getvalue()
                if suppressed_text.strip():
                    logger.debug(f"算子内部输出已被抑制: {suppressed_text[:200]}...")

            logger.info(f"算子执行完成，输出：{json.dumps(r, ensure_ascii=False, indent=2)}")

            # 输出结构检测
            if isinstance(r, dict) and "data" in r:
                try:
                    keys = list(r["data"].keys())
                except Exception:
                    keys = []
                logger.info(f"算子输出 data 字段 keys: {keys}")

            # 存储节点输出到上下文，供后续节点引用
            self.ctx.set_node_output(node.id, r)

            log["status"] = "success"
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

            log["status"] = "fail"
            log["error"] = str(e)

        finally:
            duration = int((time.time() - start) * 1000)
            log["latency_ms"] = duration

            # ===== 设置 end_time =====
            log["end_time"] = time.strftime("%Y-%m-%d %H:%M:%S", time.localtime())

            logger.info(f"节点执行耗时：{duration} ms")
            logger.info(f"===== 节点结束：{node.name} ({node.id}) =====")

        return {"current_node": node.id}