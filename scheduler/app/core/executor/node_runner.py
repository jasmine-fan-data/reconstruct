import time
import json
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
        log = next(l for l in self.node_logs if l["node_id"] == node.id)

        logger.info(f"===== 执行节点：{node.name} ({node.id}) =====")
        logger.info(f"算子 ID: {node.operator_id}")
        logger.info(f"原始输入配置: {json.dumps(node.inputs, ensure_ascii=False, indent=2)}")

        log["status"] = "executing"
        start = time.time()

        try:
            # 变量渲染
            resolved = self.ctx.render_value(node.inputs)
            logger.info(f"解析后实际入参: {json.dumps(resolved, ensure_ascii=False, indent=2)}")

            # 在某些模式下（例如答案聚合流式输出），可以选择跳过部分算子，
            # 由外层统一处理，避免重复调用大模型。
            if self.skip_operator_ids and node.operator_id in self.skip_operator_ids:
                logger.info(
                    f"当前算子 {node.operator_id} 已配置为跳过执行，由外层流程单独处理。"
                )
                # 仍然占位一份输出，避免后续通过 ctx.get_node_output 访问时报错
                self.ctx.set_node_output(node.id, {"skipped": True})
                log["status"] = "success"
                log["error"] = None
                return {"current_node": node.id}

            operator = load_operator(node.operator_id)
            logger.info("调用算子执行...")

            r = operator(resolved)
            if hasattr(r, "__await__"):
                r = await r

            logger.info(f"算子执行完成，输出：{json.dumps(r, ensure_ascii=False, indent=2)}")

            # 输出结构检测
            if isinstance(r, dict) and "data" in r:
                logger.info(f"算子输出 data 字段 keys: {list(r['data'].keys())}")

            # 存储节点输出
            self.ctx.set_node_output(node.id, r)

            log["status"] = "success"
            log["error"] = None

        except Exception as e:
            logger.error(f"节点执行失败：{node.name} ({node.id})")
            logger.error(f"异常类型: {type(e).__name__}")
            logger.error(f"异常信息: {e}")

            logger.error("节点上下文输出：")
            for k, v in self.ctx.node_outputs.items():
                logger.error(f" {k}: {json.dumps(v, ensure_ascii=False, indent=2)}")

            log["status"] = "fail"
            log["error"] = str(e)

        finally:
            duration = int((time.time() - start) * 1000)
            log["latency_ms"] = duration
            logger.info(f"节点执行耗时：{duration} ms")
            logger.info(f"===== 节点结束：{node.name} ({node.id}) =====")

        return {"current_node": node.id}
