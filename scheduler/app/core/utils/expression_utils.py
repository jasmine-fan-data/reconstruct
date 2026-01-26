# -*- coding: utf-8 -*-

import ast
import operator
from typing import Dict, Any
from loguru import logger


class ExpressionEvaluator:
    """表达式求值器"""

    # 允许的操作符
    ALLOWED_OPERATORS = {
        ast.Add: operator.add,
        ast.Sub: operator.sub,
        ast.Mult: operator.mul,
        ast.Div: operator.truediv,
        ast.FloorDiv: operator.floordiv,
        ast.Pow: operator.pow,
        ast.Mod: operator.mod,
        ast.USub: operator.neg,
        ast.UAdd: operator.pos,
        ast.Eq: operator.eq,
        ast.NotEq: operator.ne,
        ast.Lt: operator.lt,
        ast.LtE: operator.le,
        ast.Gt: operator.gt,
        ast.GtE: operator.ge,
        ast.Is: operator.is_,
        ast.IsNot: operator.is_not,
        ast.In: lambda a, b: a in b,
        ast.NotIn: lambda a, b: a not in b,
        ast.And: lambda a, b: a and b,
        ast.Or: lambda a, b: a or b,
        ast.Not: operator.not_,
    }

    # 允许的函数
    ALLOWED_FUNCTIONS = {
        'len': len,
        'str': str,
        'int': int,
        'float': float,
        'bool': bool,
        'list': list,
        'dict': dict,
        'tuple': tuple,
        'set': set,
        'min': min,
        'max': max,
        'abs': abs,
        'sum': sum,
        'any': any,
        'all': all,
    }

    @staticmethod
    def safe_eval_expression(expression: str, context: Dict[str, Any]) -> Any:
        """
        安全地评估表达式
        """
        try:
            # 预处理表达式：自动为未加引号的字符串标识符添加引号
            processed_expression = ExpressionEvaluator._preprocess_expression(expression)

            # 解析AST
            tree = ast.parse(processed_expression, mode='eval')

            # 安全检查
            if not ExpressionEvaluator._is_ast_safe(tree):
                raise ValueError(f"表达式包含不安全的内容: {expression}")

            # 编译代码对象
            code = compile(tree, '<string>', 'eval')

            # 准备执行环境
            eval_globals = {
                '__builtins__': {
                    **ExpressionEvaluator.ALLOWED_FUNCTIONS,
                    'None': None,
                    'True': True,
                    'False': False,
                }
            }

            # 评估表达式
            return eval(code, eval_globals, context)

        except SyntaxError as e:
            logger.error(f"表达式语法错误: {expression}, 错误: {e}")
            raise
        except Exception as e:
            logger.error(f"表达式评估失败: {expression}, 错误: {e}")
            raise ValueError(f"表达式评估失败: {e}")

    @staticmethod
    def _preprocess_expression(expression: str) -> str:
        """
        预处理表达式

        支持两种形式的条件表达式：
        1. data.intent_label == 'knowledge_base'  (有引号)
        2. data.intent_label == knowledge_base    (无引号)
        """
        if not expression:
            return expression

        # 使用 AST 分析表达式，安全地处理
        try:
            tree = ast.parse(expression, mode='eval')
            processed = ExpressionEvaluator._process_ast_node(tree.body)
            # 将 AST 转换回字符串
            return ast.unparse(processed) if hasattr(ast, 'unparse') else expression
        except:
            # 如果 AST 解析失败，使用正则表达式进行简单处理
            return ExpressionEvaluator._preprocess_with_regex(expression)

    @staticmethod
    def _process_ast_node(node):
        """
        递归处理 AST 节点，为未加引号的字符串标识符添加引号
        """
        if isinstance(node, ast.Compare):
            # 处理比较表达式
            node.left = ExpressionEvaluator._process_ast_node(node.left)
            for i in range(len(node.comparators)):
                node.comparators[i] = ExpressionEvaluator._process_ast_node(node.comparators[i])

            # 检查操作符是否为 '=='、'!='、'in'、'not in' 等
            for i in range(len(node.ops)):
                if isinstance(node.ops[i], (ast.Eq, ast.NotEq, ast.In, ast.NotIn)):
                    # 检查右侧是否为标识符（可能是未加引号的字符串）
                    if i < len(node.comparators):
                        comparand = node.comparators[i]
                        if isinstance(comparand, ast.Name):
                            # 将标识符转换为字符串常量
                            node.comparators[i] = ast.Constant(value=comparand.id)

            return node

        elif isinstance(node, ast.BoolOp):
            # 处理布尔表达式
            for i in range(len(node.values)):
                node.values[i] = ExpressionEvaluator._process_ast_node(node.values[i])
            return node

        elif isinstance(node, ast.BinOp):
            # 处理二元表达式
            node.left = ExpressionEvaluator._process_ast_node(node.left)
            node.right = ExpressionEvaluator._process_ast_node(node.right)
            return node

        elif isinstance(node, ast.UnaryOp):
            # 处理一元表达式
            node.operand = ExpressionEvaluator._process_ast_node(node.operand)
            return node

        elif isinstance(node, ast.Call):
            # 处理函数调用
            node.func = ExpressionEvaluator._process_ast_node(node.func)
            for i in range(len(node.args)):
                node.args[i] = ExpressionEvaluator._process_ast_node(node.args[i])
            for i in range(len(node.keywords)):
                node.keywords[i].value = ExpressionEvaluator._process_ast_node(node.keywords[i].value)
            return node

        elif isinstance(node, ast.Subscript):
            # 处理下标访问
            node.value = ExpressionEvaluator._process_ast_node(node.value)
            node.slice = ExpressionEvaluator._process_ast_node(node.slice)
            return node

        elif isinstance(node, ast.Attribute):
            # 处理属性访问
            node.value = ExpressionEvaluator._process_ast_node(node.value)
            return node

        elif isinstance(node, ast.Tuple) or isinstance(node, ast.List):
            # 处理元组或列表
            for i in range(len(node.elts)):
                node.elts[i] = ExpressionEvaluator._process_ast_node(node.elts[i])
            return node

        elif isinstance(node, ast.Dict):
            # 处理字典
            for i in range(len(node.keys)):
                if node.keys[i]:
                    node.keys[i] = ExpressionEvaluator._process_ast_node(node.keys[i])
                node.values[i] = ExpressionEvaluator._process_ast_node(node.values[i])
            return node

        else:
            # 其他节点类型直接返回
            return node

    @staticmethod
    def _preprocess_with_regex(expression: str) -> str:
        """
        使用正则表达式预处理表达式（作为 AST 处理的备选方案）

        这个方法会识别比较操作符（==, !=, in, not in）两侧的标识符，
        并将右侧的标识符（如果存在且不是数字、布尔值或变量名）转换为字符串。
        """
        import re

        # 定义比较操作符的正则表达式模式
        comparison_patterns = [
            # 处理 == 操作符
            (r'([=!]=\s*)([a-zA-Z_][a-zA-Z0-9_]*)(?!\s*(?:["\']|\.|\(|\)|\d|True|False|None))', r'\1"\2"'),
            # 处理 in 操作符
            (r'(in\s+)([a-zA-Z_][a-zA-Z0-9_]*)(?!\s*(?:["\']|\.|\(|\)|\d|True|False|None))', r'\1"\2"'),
            # 处理 not in 操作符
            (r'(not\s+in\s+)([a-zA-Z_][a-zA-Z0-9_]*)(?!\s*(?:["\']|\.|\(|\)|\d|True|False|None))', r'\1"\2"'),
        ]

        result = expression
        for pattern, replacement in comparison_patterns:
            result = re.sub(pattern, replacement, result)

        return result

    @staticmethod
    def _is_ast_safe(node) -> bool:
        """检查AST节点是否安全"""
        # 允许的节点类型
        ALLOWED_NODES = {
            ast.Expression, ast.Expr, ast.BinOp, ast.UnaryOp,
            ast.Compare, ast.BoolOp, ast.Name, ast.Constant,
            ast.Attribute, ast.Subscript, ast.Index, ast.Slice,
            ast.Tuple, ast.List, ast.Dict, ast.Call, ast.keyword,
            ast.Load, ast.Store, ast.Del,
            ast.Eq, ast.NotEq, ast.Lt, ast.LtE, ast.Gt, ast.GtE,
            ast.Is, ast.IsNot, ast.In, ast.NotIn,
        }

        # 允许的比较操作符
        ALLOWED_CMP_OPS = {
            ast.Eq, ast.NotEq, ast.Lt, ast.LtE,
            ast.Gt, ast.GtE, ast.Is, ast.IsNot,
            ast.In, ast.NotIn,
        }

        class SafeEvalVisitor(ast.NodeVisitor):
            def __init__(self):
                self.unsafe = False

            def generic_visit(self, node):
                # 检查节点类型是否允许
                node_type = type(node)

                # 处理特殊情况：比较操作符节点
                if isinstance(node, ast.cmpop):
                    if node_type not in ALLOWED_CMP_OPS:
                        self.unsafe = True
                        logger.warning(f"发现不允许的比较操作符: {node_type.__name__}")
                # 处理其他节点类型
                elif node_type not in ALLOWED_NODES:
                    self.unsafe = True
                    logger.warning(f"发现不允许的节点类型: {node_type.__name__}")

                super().generic_visit(node)

            def visit_Call(self, node):
                if isinstance(node.func, ast.Name):
                    if node.func.id not in ExpressionEvaluator.ALLOWED_FUNCTIONS:
                        self.unsafe = True
                        logger.warning(f"发现不允许的函数调用: {node.func.id}")
                super().generic_visit(node)

        visitor = SafeEvalVisitor()
        visitor.visit(node)
        return not visitor.unsafe