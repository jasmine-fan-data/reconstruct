# -*- coding: utf-8 -*-

import time
import uuid
import ast
import operator
import json
import re
import hashlib
from urllib.parse import urlparse
from datetime import datetime
from pathlib import Path
from typing import Dict, Any, Optional, Union
from types import SimpleNamespace
from loguru import logger


class TimeUtils:
    """时间工具类"""

    @staticmethod
    def gen_run_id() -> str:
        """生成运行ID"""
        return f"run-{int(time.time() * 1000)}-{uuid.uuid4().hex[:8]}"

    @staticmethod
    def gen_trace_id(existing_trace_id: Optional[str] = None) -> str:
        """生成跟踪ID"""
        if existing_trace_id and existing_trace_id.strip():
            return existing_trace_id.strip()
        return f"trace-{uuid.uuid4().hex[:8]}"

    @staticmethod
    def get_formatted_time() -> str:
        """获取格式化的时间字符串"""
        return datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    @staticmethod
    def get_timestamp() -> float:
        """获取当前时间戳"""
        return time.time()

    @staticmethod
    def calculate_latency_ms(start_timestamp: float, end_timestamp: float) -> int:
        """计算耗时（毫秒）"""
        return int((end_timestamp - start_timestamp) * 1000)

    @staticmethod
    def format_duration(seconds: float) -> str:
        """格式化持续时间"""
        if seconds < 60:
            return f"{seconds:.2f}s"
        else:
            minutes = seconds // 60
            remaining_seconds = seconds % 60
            return f"{int(minutes)}m {remaining_seconds:.2f}s"


class PathUtils:
    """路径工具类"""

    @staticmethod
    def parse_cache_key(operator_code: str, operator_version: Optional[str] = None) -> str:
        """生成缓存键"""
        if operator_version:
            clean_version = operator_version.replace('.', '_')
            return f"{operator_code}_{clean_version}"
        return operator_code

    @staticmethod
    def build_zip_name(operator_code: str, operator_version: Optional[str] = None) -> str:
        """构建zip文件名"""
        if operator_version:
            return f"{operator_code}_{operator_version.replace('.', '_')}.zip"
        return f"{operator_code}.zip"

    @staticmethod
    def normalize_path(path: Union[str, Path], base_dir: Optional[Path] = None) -> Path:
        """规范化路径"""
        if isinstance(path, str):
            path = Path(path)

        if not path.is_absolute() and base_dir:
            path = base_dir / path

        return path.resolve()

    @staticmethod
    def safe_delete(path: Path) -> bool:
        """安全删除文件或目录"""
        if not path.exists():
            return True

        try:
            if path.is_file():
                path.unlink()
            else:
                import shutil
                shutil.rmtree(path)
            logger.debug(f"已删除: {path}")
            return True
        except Exception as e:
            logger.warning(f"删除失败: {path}, error: {e}")
            return False


class DataUtils:
    """数据处理工具类"""

    @staticmethod
    def dict_to_simplenamespace(d: Dict) -> SimpleNamespace:
        """把 dict 转成支持点号访问的对象"""
        if not isinstance(d, dict):
            return d
        return SimpleNamespace(**{k: DataUtils.dict_to_simplenamespace(v) for k, v in d.items()})

    @staticmethod
    def safe_getattr(obj: Any, attr_path: str, default=None) -> Any:
        """安全地获取嵌套属性，支持点号路径"""
        if not attr_path:
            return default

        parts = attr_path.split('.')
        current = obj

        for part in parts:
            if hasattr(current, part):
                current = getattr(current, part)
            elif isinstance(current, dict) and part in current:
                current = current[part]
            else:
                return default

        return current

    @staticmethod
    def safe_json_dumps(data: Any, ensure_ascii: bool = False, indent: int = 2) -> str:
        """安全的JSON序列化，处理非JSON序列化对象"""

        def default_serializer(obj):
            if hasattr(obj, '__dict__'):
                return obj.__dict__
            elif hasattr(obj, 'dict'):
                return obj.dict()
            elif hasattr(obj, 'json'):
                return obj.json()
            else:
                return str(obj)

        return json.dumps(data, ensure_ascii=ensure_ascii, indent=indent, default=default_serializer)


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


class ExecutionTimer:
    """执行计时器"""

    def __init__(self):
        self.time_utils = TimeUtils()
        self.start_time = None
        self.end_time = None
        self.start_timestamp = None
        self.end_timestamp = None

    def start(self):
        """开始计时"""
        self.start_time = self.time_utils.get_formatted_time()
        self.start_timestamp = self.time_utils.get_timestamp()
        return self.start_time

    def end(self):
        """结束计时"""
        self.end_time = self.time_utils.get_formatted_time()
        self.end_timestamp = self.time_utils.get_timestamp()
        return self.end_time

    def get_latency_ms(self) -> int:
        """获取耗时（毫秒）"""
        if self.start_timestamp and self.end_timestamp:
            return self.time_utils.calculate_latency_ms(self.start_timestamp, self.end_timestamp)
        return 0

    def get_formatted_duration(self) -> str:
        """获取格式化的持续时间"""
        latency_ms = self.get_latency_ms()
        seconds = latency_ms / 1000
        return self.time_utils.format_duration(seconds)


def parse_endpoint_url(endpoint: str) -> tuple:
    """
    解析端点URL

    Args:
        endpoint: 端点URL

    Returns:
        (clean_endpoint, bucket_name) 元组
    """

    original_endpoint = endpoint

    if not endpoint.startswith(('http://', 'https://')):
        endpoint = f'http://{endpoint}'

    try:
        parsed = urlparse(endpoint)
        clean_endpoint = parsed.netloc

        if parsed.port:
            clean_endpoint = f"{parsed.hostname}:{parsed.port}"
        else:
            clean_endpoint = parsed.hostname

        bucket_from_path = None
        if parsed.path and parsed.path != '/':
            path_parts = parsed.path.strip('/').split('/')
            if path_parts:
                bucket_candidate = path_parts[0]
                if re.match(r'^[a-z0-9][a-z0-9\.\-]{1,61}[a-z0-9]$', bucket_candidate):
                    bucket_from_path = bucket_candidate
                    logger.debug(f"从端点路径中发现存储桶名: {bucket_from_path}")

        return clean_endpoint, bucket_from_path

    except Exception as e:
        logger.warning(f"解析端点URL失败 {original_endpoint}: {e}")
        return original_endpoint, None


class TypeUtils:
    """类型转换工具类"""

    @staticmethod
    def str_to_bool(value: Union[str, bool, int]) -> bool:
        """
        将各种格式的布尔值转换为Python布尔值
        支持: true, True, "true", "True", "1", 1, "yes", "on" 等
        """
        if isinstance(value, bool):
            return value
        if isinstance(value, int):
            return bool(value)
        if isinstance(value, str):
            value_lower = value.strip().lower()
            if value_lower in ('true', '1', 'yes', 'on', 't', 'y'):
                return True
            elif value_lower in ('false', '0', 'no', 'off', 'f', 'n'):
                return False
        return bool(value)

    @staticmethod
    def normalize_bool_string(value: str) -> str:
        """将各种布尔值字符串统一为 'true' 或 'false'"""
        if TypeUtils.str_to_bool(value):
            return 'true'
        return 'false'


class HashUtils:
    """哈希工具类"""

    @staticmethod
    def calculate_file_md5(file_path: Path) -> str:
        """
        计算文件的MD5哈希值

        Args:
            file_path: 文件路径

        Returns:
            文件的MD5哈希值
        """
        md5_hash = hashlib.md5()

        with open(file_path, 'rb') as f:
            for chunk in iter(lambda: f.read(4096), b''):
                md5_hash.update(chunk)

        return md5_hash.hexdigest()

    @staticmethod
    def verify_file_md5(file_path: Path, expected_md5: str) -> bool:
        """
        验证文件的MD5哈希值

        Args:
            file_path: 文件路径
            expected_md5: 预期的MD5哈希值

        Returns:
            MD5哈希值是否匹配
        """
        if not file_path.exists():
            return False

        actual_md5 = HashUtils.calculate_file_md5(file_path)
        return actual_md5 == expected_md5.lower()