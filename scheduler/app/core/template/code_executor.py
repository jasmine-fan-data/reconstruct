# -*- coding: utf-8 -*-

import asyncio
import traceback
from typing import Dict, Any
from loguru import logger

# 允许的安全内置函数
SAFE_BUILTINS = {
    # 基础
    'print': print,
    'len': len,
    'str': str,
    'int': int,
    'float': float,
    'bool': bool,
    'list': list,
    'dict': dict,
    'tuple': tuple,
    'set': set,
    'type': type,
    'isinstance': isinstance,
    # 数学与比较
    'min': min,
    'max': max,
    'sum': sum,
    'abs': abs,
    'round': round,
    'pow': pow,
    'divmod': divmod,
    'hash': hash,
    'callable': callable,
    # 序列/迭代器
    'enumerate': enumerate,
    'zip': zip,
    'range': range,
    'sorted': sorted,
    'reversed': reversed,
    'map': map,
    'filter': filter,
    'any': any,
    'all': all,
    # 属性访问
    'getattr': getattr,
    'setattr': setattr,
    'hasattr': hasattr,
    # 字符/字符串
    'chr': chr,
    'ord': ord,
    'repr': repr,
    'ascii': ascii,
    # 动态导入（核心）
    '__import__': __import__,
}


class CodeExecutor:
    """安全执行用户提供的 Python 代码字符串"""

    @staticmethod
    async def execute(
        code: str,
        context: Dict[str, Any],
        upstream: Dict[str, Any],
        timeout_seconds: float = 30.0
    ) -> Dict[str, Any]:
        """
        在受限环境中执行代码，返回结果字典。
        代码必须定义一个名为 'main' 的函数，接收一个参数（context），返回结果。
        示例：
            def main(ctx):
                return {"upper": ctx["text"].upper()}
        """
        # 构建受限的全局命名空间
        safe_globals = {
            '__builtins__': SAFE_BUILTINS,
            'context': context,
            'upstream': upstream,
        }

        try:
            # 编译代码
            compiled = compile(code, '<code_node>', 'exec')
        except SyntaxError as e:
            logger.error(f"代码语法错误: {e}")
            raise ValueError(f"代码语法错误: {e}")

        # 在独立线程中执行（避免阻塞事件循环）
        def _run():
            local_ns = {}
            try:
                exec(compiled, safe_globals, local_ns)
            except Exception as e:
                logger.error(f"代码执行异常: {e}\n{traceback.format_exc()}")
                raise RuntimeError(f"代码执行异常: {e}")

            # 检查是否定义了 main 函数
            if 'main' not in local_ns:
                raise ValueError("代码中必须定义 main(context) 函数")
            main_func = local_ns['main']
            if not callable(main_func):
                raise ValueError("main 必须是可调用函数")

            # 调用 main 函数
            try:
                result = main_func(context)
            except Exception as e:
                logger.error(f"调用 main 函数时出错: {e}\n{traceback.format_exc()}")
                raise RuntimeError(f"main 函数执行失败: {e}")

            # 确保返回字典
            if not isinstance(result, dict):
                raise TypeError("main 函数必须返回字典类型")
            return result

        # 使用线程执行，并设置超时
        try:
            result = await asyncio.wait_for(
                asyncio.to_thread(_run),
                timeout=timeout_seconds
            )
            return result
        except asyncio.TimeoutError:
            logger.error(f"代码执行超时 ({timeout_seconds}秒)")
            raise TimeoutError(f"代码执行超时 ({timeout_seconds}秒)")
        except Exception as e:
            # 重新抛出以便上层捕获
            raise