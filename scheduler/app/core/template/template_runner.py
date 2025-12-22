# -*- coding: utf-8 -*-

import time
import json
from loguru import logger

from ..operator.operator_runner import OperatorRunner


class TemplateRunner:
    """模板运行器，负责执行模板中的节点"""

    def __init__(self, ctx, node_logs):
        self.ctx = ctx
        self.node_logs = node_logs
        self.operator_runner = OperatorRunner(ctx, node_logs)

    async def run(self, node):
        """执行模板节点"""
        log = next((l for l in self.node_logs if l["node_id"] == node.id), None)
        if not log:
            operator_type = getattr(node, 'operators_type_name', None) or "unknown"
            log = {
                "node": node.name,
                "node_id": node.id,
                "operator_id": node.operator_id,
                "operator_code": node.operator_code,
                "operator_type": operator_type,
                "status": "skipped",
                "latency_ms": 0,
                "error": None,
                "inputs": None,
                "output": None,
                "start_time": None,
                "end_time": None
            }
            self.node_logs.append(log)

        # 如果当前节点在跳过执行的节点ID集合中，则跳过执行
        if node.id in self.operator_runner.skip_operator_ids:
            logger.info(f"跳过执行节点：{node.name} ({node.id})，节点ID在skip_operator_ids集合中")
            log["status"] = "skipped"
            log["output"] = {"skipped": True, "message": "node_skipped_by_config"}
            log["end_time"] = time.strftime("%Y-%m-%d %H:%M:%S", time.localtime())
            return {"current_node": node.id}

        logger.info(f"===== 执行节点：{node.name} ({node.id}) =====")
        logger.info(f"算子 ID: {node.operator_id}")
        logger.info(f"算子代码: {node.operator_code}")
        logger.info(f"算子类型: {node.operators_type}")
        logger.info(f"发布路径: {node.published_path}")
        logger.info(f"原始输入配置: {json.dumps(node.inputs, ensure_ascii=False, indent=2)}")

        # ===== 执行起止时间 =====
        log["start_time"] = time.strftime("%Y-%m-%d %H:%M:%S", time.localtime())
        log["end_time"] = None
        start = time.time()

        try:
            # 变量渲染：把 ${...} 替换成实际的上下文数据
            resolved = self.ctx.render_value(node.inputs)
            logger.info(f"解析后实际入参: {json.dumps(resolved, ensure_ascii=False, indent=2)}")

            # 日志里的 inputs 字段，记录的就是"算子真正收到的完整入参"
            log["inputs"] = resolved

            # 加载算子
            operator = self.operator_runner.load_operator(node)
            logger.info("调用算子执行...")

            # 执行算子
            r = await self.operator_runner.run_operator(operator, resolved)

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