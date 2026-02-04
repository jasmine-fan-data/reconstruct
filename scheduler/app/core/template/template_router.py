# -*- coding: utf-8 -*-

import re
import traceback
from typing import List
from loguru import logger

from ...models.schemas import RouterConstants, FlowEdge
from ..common.constants import NodeStatus
from ..utils.data_utils import DataUtils
from ..utils.expression_utils import ExpressionEvaluator
from ..utils.time_utils import TimeUtils


class TemplateRouter:

    def __init__(self, flow, ctx):
        self.flow = flow
        self.ctx = ctx

    def next(self, current):
        edges = [e for e in self.flow.edges if e.source == current]
        logger.info(f"[路由] 当前节点: {current}, 出边数量: {len(edges)}")

        if not edges:
            logger.info(f"[路由] 无出边 → {RouterConstants.FLOW_END}")

            # 获取节点日志并更新状态
            if hasattr(self.ctx, 'node_logs'):
                for log in self.ctx.node_logs:
                    if isinstance(log, dict):
                        if log.get("node_id") == current and log.get("status") not in [NodeStatus.SUCCESS,
                                                                                       NodeStatus.FAIL]:
                            log["status"] = NodeStatus.SKIPPED
                            log["end_time"] = TimeUtils.get_formatted_time()
                    elif hasattr(log, 'node_id'):
                        if log.node_id == current and log.status not in [NodeStatus.SUCCESS, NodeStatus.FAIL]:
                            log.status = NodeStatus.SKIPPED
                            log.end_time = TimeUtils.get_formatted_time()

            return RouterConstants.FLOW_END

        # 首先检查无条件边
        for e in edges:
            if not e.condition:
                logger.info(f"[路由] 无条件 → 选择 {e.target}")
                return e.target

        # 然后检查有条件边
        for e in edges:
            if e.condition and self._eval_condition(e.condition, current):
                logger.info(f"[路由] 条件满足 → 选择 {e.target}")
                return e.target

        logger.info(f"[路由] 所有条件均不满足 → {RouterConstants.FLOW_END}")

        # 获取节点日志并更新状态
        if hasattr(self.ctx, 'node_logs'):
            for log in self.ctx.node_logs:
                if isinstance(log, dict):
                    if log.get("node_id") == current and log.get("status") not in [NodeStatus.SUCCESS, NodeStatus.FAIL]:
                        log["status"] = NodeStatus.SKIPPED
                        log["end_time"] = TimeUtils.get_formatted_time()
                elif hasattr(log, 'node_id'):
                    if log.node_id == current and log.status not in [NodeStatus.SUCCESS, NodeStatus.FAIL]:
                        log.status = NodeStatus.SKIPPED
                        log.end_time = TimeUtils.get_formatted_time()

        return RouterConstants.FLOW_END

    def next_parallel(self, current, edges: List[FlowEdge] = None):
        """并行路由 - 返回所有满足条件的目标节点列表"""
        if edges is None:
            edges = [e for e in self.flow.edges if e.source == current]

        logger.info(f"[并行路由] 当前节点: {current}, 出边数量: {len(edges)}")

        if not edges:
            logger.info(f"[并行路由] 无出边 → [{RouterConstants.FLOW_END}]")

            # 获取节点日志并更新状态
            if hasattr(self.ctx, 'node_logs'):
                for log in self.ctx.node_logs:
                    if isinstance(log, dict):
                        if log.get("node_id") == current and log.get("status") not in [NodeStatus.SUCCESS,
                                                                                       NodeStatus.FAIL]:
                            log["status"] = NodeStatus.SKIPPED
                            log["end_time"] = TimeUtils.get_formatted_time()
                    elif hasattr(log, 'node_id'):
                        if log.node_id == current and log.status not in [NodeStatus.SUCCESS, NodeStatus.FAIL]:
                            log.status = NodeStatus.SKIPPED
                            log.end_time = TimeUtils.get_formatted_time()

            return [RouterConstants.FLOW_END]

        # 收集所有满足条件的边
        targets = []

        # 首先添加所有无条件边
        for e in edges:
            if not e.condition:
                logger.info(f"[并行路由] 无条件边 → 添加 {e.target}")
                if e.target not in targets:
                    targets.append(e.target)

        # 然后添加所有条件满足的边
        for e in edges:
            if e.condition and self._eval_condition(e.condition, current):
                logger.info(f"[并行路由] 条件满足 → 添加 {e.target}")
                if e.target not in targets:
                    targets.append(e.target)

        # 如果没有满足条件的边，返回FLOW_END
        if not targets:
            logger.info(f"[并行路由] 无满足条件的边 → [{RouterConstants.FLOW_END}]")
            return [RouterConstants.FLOW_END]

        logger.info(f"[并行路由] 返回目标节点列表: {targets}")
        return targets

    def _eval_condition(self, cond, node_id):
        """安全评估条件表达式"""
        output = self.ctx.get_node_output(node_id)
        if not output:
            logger.warning(f"节点 {node_id} 没有输出")
            return False

        # 获取节点的 data 字段
        raw_data = output.get("data", {})

        # 如果 raw_data 为空，尝试直接使用 output
        if not raw_data:
            raw_data = output

        # 确保 raw_data 是字典类型
        if not isinstance(raw_data, dict):
            logger.warning(f"节点 {node_id} 的输出不是字典类型: {type(raw_data)}")
            return False

        try:
            # 将字典转换为支持点号访问的对象
            data_obj = DataUtils.dict_to_simplenamespace(raw_data)

            # 创建增强的上下文
            context = {
                "data": data_obj,
            }

            # 在求值前预处理条件表达式 - 替换所有布尔值表示
            processed_cond = self._preprocess_condition(cond)

            # 使用安全表达式求值
            result = ExpressionEvaluator.safe_eval_expression(processed_cond, context)

            # 获取数据中的hit值用于日志记录
            hit_value = raw_data.get('hit', 'not found')
            logger.info(
                f"[路由判断] 原始条件: {cond}, 处理后: {processed_cond}, hit值: {hit_value} (类型: {type(hit_value)}) → {result}")

            return bool(result)
        except (ValueError, SyntaxError) as e:
            logger.warning(f"路由条件解析失败: {cond}, 错误: {e}")
            logger.debug(f"条件评估失败堆栈: {traceback.format_exc()}")
            return False
        except Exception as e:
            logger.warning(f"路由条件评估异常: {cond}, 错误: {e}")
            logger.debug(f"条件评估异常堆栈: {traceback.format_exc()}")
            return False

    def _preprocess_condition(self, condition: str) -> str:
        """
        预处理条件表达式，统一布尔值格式
        """
        if not condition:
            return condition

        # 先把带引号的字符串布尔值替换成布尔值
        replacements = [
            (r'"true"', 'True'),
            (r"'true'", 'True'),
            (r'"True"', 'True'),
            (r"'True'", 'True'),
            (r'"false"', 'False'),
            (r"'false'", 'False'),
            (r'"False"', 'False'),
            (r"'False'", 'False'),
        ]

        processed = condition
        for pattern, replacement in replacements:
            processed = re.sub(pattern, replacement, processed)

        # 再替换不带引号的布尔值
        word_replacements = [
            (r'\btrue\b', 'True'),
            (r'\bTrue\b', 'True'),
            (r'\bfalse\b', 'False'),
            (r'\bFalse\b', 'False'),
        ]

        for pattern, replacement in word_replacements:
            processed = re.sub(pattern, replacement, processed)

        return processed