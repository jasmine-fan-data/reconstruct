import time
import json
from loguru import logger
from ...core.operator_loader import load_operator


class NodeRunner:
    def __init__(self, ctx, node_logs):
        self.ctx = ctx
        self.node_logs = node_logs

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
