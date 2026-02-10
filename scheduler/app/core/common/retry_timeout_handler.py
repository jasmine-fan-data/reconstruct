# -*- coding: utf-8 -*-

import asyncio
from typing import Dict, Any, Callable, Optional
from loguru import logger

from .config_accessor import ConfigAccessor


class RetryTimeoutHandler:
    """重试和超时处理器"""

    def __init__(self, config_accessor: Optional[ConfigAccessor] = None):
        self.config_accessor = config_accessor or ConfigAccessor()

    async def execute_with_retry_timeout(
            self,
            func: Callable,
            func_args: tuple = (),
            func_kwargs: Dict[str, Any] = None,
            node_id: Optional[str] = None,
            node_name: Optional[str] = None,
            max_retries: Optional[int] = None,
            timeout_ms: Optional[int] = None,
            retry_interval_ms: Optional[int] = None
    ) -> Dict[str, Any]:
        """
        执行函数并支持重试和超时

        Args:
            func: 要执行的函数
            func_args: 函数位置参数
            func_kwargs: 函数关键字参数
            node_id: 节点ID
            node_name: 节点名称
            max_retries: 最大重试次数（None时使用默认值）
            timeout_ms: 超时时间（毫秒，None时使用默认值）
            retry_interval_ms: 重试间隔（毫秒，None时使用默认值）

        Returns:
            执行结果字典，包含：
            - success: 是否成功
            - result: 执行结果（成功时）
            - error: 错误信息（失败时）
            - timeout: 是否超时
            - retry_count: 重试次数
            - timeout_count: 超时次数
        """
        if func_kwargs is None:
            func_kwargs = {}

        # 获取默认配置
        default_max_retries = self.config_accessor.get_node_defaults_value('max_retries', 0)
        default_timeout_ms = self.config_accessor.get_node_defaults_value('timeout_ms', 30000)
        default_retry_interval_ms = self.config_accessor.get_node_defaults_value('retry_interval_ms', 200)

        # 使用节点配置或默认配置
        actual_max_retries = max_retries if max_retries is not None else default_max_retries
        actual_timeout_ms = timeout_ms if timeout_ms is not None else default_timeout_ms
        actual_retry_interval_ms = retry_interval_ms if retry_interval_ms is not None else default_retry_interval_ms

        # 转换为秒
        timeout_seconds = actual_timeout_ms / 1000.0
        retry_interval_seconds = actual_retry_interval_ms / 1000.0

        node_info = f"{node_name} ({node_id})" if node_id and node_name else f"节点 {node_id}" if node_id else "未知节点"

        logger.info(f"{node_info} 执行配置: 最大重试次数={actual_max_retries}, 超时时间={actual_timeout_ms}ms, 重试间隔={actual_retry_interval_ms}ms")

        last_error = None
        timeout_count = 0
        retry_count = 0

        for attempt in range(actual_max_retries + 1):
            attempt_number = attempt + 1
            logger.info(f"{node_info} 第{attempt_number}次执行 (总尝试次数: {actual_max_retries + 1})")

            try:
                # 使用asyncio.wait_for实现超时
                if asyncio.iscoroutinefunction(func):
                    result = await asyncio.wait_for(
                        func(*func_args, **func_kwargs),
                        timeout=timeout_seconds
                    )
                else:
                    # 同步函数转换为异步执行
                    loop = asyncio.get_event_loop()
                    result = await asyncio.wait_for(
                        loop.run_in_executor(None, func, *func_args, **func_kwargs),
                        timeout=timeout_seconds
                    )

                # 检查执行结果状态码
                if isinstance(result, dict):
                    code = result.get('code')
                    if code is not None and code not in [200, 206]:
                        error_msg = result.get('msg', f"算子执行状态异常: {code}")
                        raise RuntimeError(f"执行失败: {error_msg}")

                # 执行成功
                logger.info(f"{node_info} 第{attempt_number}次执行成功")
                return {
                    "success": True,
                    "result": result,
                    "error": None,
                    "timeout": False,
                    "retry_count": attempt,
                    "timeout_count": timeout_count
                }

            except asyncio.TimeoutError:
                last_error = f"算子执行超时 (超时限制：{actual_timeout_ms}ms)"
                timeout_count += 1
                logger.warning(f"{node_info} 第{attempt_number}次执行超时 (超时次数: {timeout_count})")

            except Exception as e:
                last_error = str(e)
                logger.warning(f"{node_info} 第{attempt_number}次执行失败: {e}")

            # 如果不是最后一次尝试，等待后重试
            if attempt < actual_max_retries:
                logger.info(f"{node_info} 等待{retry_interval_seconds}秒后重试...")
                await asyncio.sleep(retry_interval_seconds)
                retry_count += 1

        # 所有尝试都失败
        logger.error(f"{node_info} 所有{actual_max_retries + 1}次尝试均失败")

        return {
            "success": False,
            "result": None,
            "error": last_error,
            "timeout": timeout_count > 0,
            "retry_count": retry_count,
            "timeout_count": timeout_count
        }


class NodeExecutionResult:
    """节点执行结果封装"""

    def __init__(self, success: bool, result: Any = None, error: str = None,
                 timeout: bool = False, retry_count: int = 0, timeout_count: int = 0):
        self.success = success
        self.result = result
        self.error = error
        self.timeout = timeout
        self.retry_count = retry_count
        self.timeout_count = timeout_count

    def to_dict(self) -> Dict[str, Any]:
        return {
            "success": self.success,
            "result": self.result,
            "error": self.error,
            "timeout": self.timeout,
            "retry_count": self.retry_count,
            "timeout_count": self.timeout_count
        }