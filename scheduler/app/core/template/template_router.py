# -*- coding: utf-8 -*-

from loguru import logger

from ...models.schemas import RouterConstants
from ..common.constants import NodeStatus
from ..common.utils import dict_to_simplenamespace, get_formatted_time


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
                        if log.get("node_id") == current and log.get("status") not in [NodeStatus.SUCCESS, NodeStatus.FAIL]:
                            log["status"] = NodeStatus.SKIPPED
                            log["end_time"] = get_formatted_time()
                    elif hasattr(log, 'node_id'):
                        if log.node_id == current and log.status not in [NodeStatus.SUCCESS, NodeStatus.FAIL]:
                            log.status = NodeStatus.SKIPPED
                            log.end_time = get_formatted_time()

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
                        log["end_time"] = get_formatted_time()
                elif hasattr(log, 'node_id'):
                    if log.node_id == current and log.status not in [NodeStatus.SUCCESS, NodeStatus.FAIL]:
                        log.status = NodeStatus.SKIPPED
                        log.end_time = get_formatted_time()

        return RouterConstants.FLOW_END

    def _eval_condition(self, cond, node_id):
        """评估条件表达式"""
        output = self.ctx.get_node_output(node_id)
        if not output:
            logger.warning(f"节点 {node_id} 没有输出")
            return False

        raw_data = output.get("data", {})

        # 确保 data 是字典类型
        if not isinstance(raw_data, dict):
            logger.warning(f"节点 {node_id} 的输出 data 不是字典类型: {type(raw_data)}")
            return False

        data = dict_to_simplenamespace(raw_data)

        try:
            # 使用安全的属性访问
            result = eval(cond, {}, {"data": data})
            logger.info(f"[路由判断] condition={cond} → {result}")
            return result
        except AttributeError as e:
            # 处理属性不存在的情况
            logger.warning(f"路由条件属性不存在: {cond}, 错误: {e}")
            return False
        except Exception as e:
            logger.warning(f"路由条件解析失败: {cond}, 错误: {e}")
            return False