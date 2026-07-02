# -*- coding: utf-8 -*-
"""
generic_filter 核心逻辑模块

负责输入解析、条件校验、字段取值、条件求值和过滤执行。
"""

import json
import operator as op
import re
from typing import Any, Dict, List, Tuple, Union

from expression_parser import parse_expression, ConditionRefNode, NotNode, AndNode, OrNode
from log import logger


_CONDITION_ID_RE = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*$")

# 表达式保留字，不允许作为 condition_id
_EXPRESSION_RESERVED_WORDS = {"AND", "OR", "NOT"}

# 字段路径 token：标识符 或 数组下标 [n]
_FIELD_PATH_TOKEN_RE = re.compile(r"[A-Za-z_][A-Za-z0-9_]*|\[\d+\]")

_VALUE_TYPE_PARSERS = {
    "string": lambda raw: raw,
    "integer": int,
    "float": float,
    "boolean": lambda raw: _parse_boolean(raw),
    "array": lambda raw: _parse_array(raw),
}

_COMPARATORS = {
    "==": op.eq,
    "!=": op.ne,
    ">": op.gt,
    ">=": op.ge,
    "<": op.lt,
    "<=": op.le,
}

_SUPPORTED_OPERATORS = {
    "==", "!=", ">", ">=", "<", "<=", "in", "not_in",
    "contains", "not_contains", "exists", "not_exists",
}

_VALID_VALUE_TYPES = {"string", "integer", "float", "boolean", "array"}


def _parse_boolean(raw: str) -> bool:
    """将字符串解析为布尔值，仅接受 'true' / 'false'（不区分大小写）。"""
    lowered = raw.strip().lower()
    if lowered == "true":
        return True
    if lowered == "false":
        return False
    raise ValueError("boolean 类型仅支持 true 或 false")


def _parse_array(raw: str) -> List[Any]:
    """将 JSON 数组字符串解析为 Python list。"""
    try:
        value = json.loads(raw)
    except json.JSONDecodeError as exc:
        raise ValueError(f"array 类型 value 必须是合法 JSON 数组: {exc}") from exc
    if not isinstance(value, list):
        raise ValueError("array 类型 value 必须解析为数组")
    return value


def parse_input_docs(input_docs_raw: Any) -> List[Dict[str, Any]]:
    """解析并校验 input_docs 参数。

    Args:
        input_docs_raw: 原始输入，期望为 JSON 对象数组的字符串。

    Returns:
        解析后的文档对象列表。

    Raises:
        ValueError: 输入格式不符合要求。
    """
    if not isinstance(input_docs_raw, str):
        raise ValueError("input_docs 必须为 JSON 字符串")

    try:
        docs = json.loads(input_docs_raw)
    except json.JSONDecodeError as exc:
        raise ValueError(f"input_docs 不是合法 JSON: {exc}") from exc

    if not isinstance(docs, list):
        raise ValueError("input_docs 解析后必须为对象数组")

    if not all(isinstance(doc, dict) for doc in docs):
        raise ValueError("input_docs 解析后数组元素必须全部为对象")

    return docs


def _parse_field_path(path: str) -> List[Union[str, int]]:
    """将字段路径字符串解析为 token 列表。

    支持点分隔的嵌套路径和数组下标，如 ``metadata.score``、``items[0].name``。

    Args:
        path: 字段路径字符串。

    Returns:
        解析后的 token 列表，字符串 token 表示对象 key，int token 表示数组下标。

    Raises:
        ValueError: 路径格式非法。
    """
    if not isinstance(path, str) or not path.strip():
        raise ValueError("field 必须为非空字符串")

    normalized = path.strip()
    if normalized.startswith(".") or normalized.endswith(".") or ".." in normalized:
        raise ValueError(f"非法字段路径: {path}")

    # 逐字符 tokenize：dots 作为分隔符跳过，识别 key 标识符和 [n] 数组下标
    parsed: List[Union[str, int]] = []
    cursor = 0
    while cursor < len(normalized):
        ch = normalized[cursor]
        if ch == ".":
            cursor += 1
            continue
        if ch == "[":
            end = normalized.find("]", cursor)
            if end == -1:
                raise ValueError(f"非法字段路径: {path}")
            parsed.append(int(normalized[cursor + 1:end]))
            cursor = end + 1
            continue
        match = re.match(r"[A-Za-z_][A-Za-z0-9_]*", normalized[cursor:])
        if not match:
            raise ValueError(f"非法字段路径: {path}")
        parsed.append(match.group(0))
        cursor += len(match.group(0))

    if not parsed:
        raise ValueError(f"非法字段路径: {path}")
    return parsed


def _resolve_field_value(doc: Dict[str, Any], field_path: str) -> Tuple[bool, Any]:
    """在文档中按路径取值。

    Args:
        doc: 文档对象。
        field_path: 字段路径字符串。

    Returns:
        (是否存在, 值)。字段不存在时返回 (False, None)。
    """
    current: Any = doc
    for token in _parse_field_path(field_path):
        if isinstance(token, str):
            if not isinstance(current, dict) or token not in current:
                return False, None
            current = current[token]
            continue

        if not isinstance(current, list) or token < 0 or token >= len(current):
            return False, None
        current = current[token]

    return True, current


def _parse_typed_value(value_type: str, raw_value: Any) -> Any:
    """按 value_type 将字符串 value 解析为对应 Python 类型。

    Raises:
        ValueError: value_type 不支持或解析失败。
    """
    if value_type not in _VALUE_TYPE_PARSERS:
        raise ValueError(f"不支持的 value_type: {value_type}")
    if not isinstance(raw_value, str):
        raise ValueError("value 必须为字符串")

    parser = _VALUE_TYPE_PARSERS[value_type]
    try:
        return parser(raw_value)
    except ValueError:
        raise
    except Exception as exc:
        raise ValueError(f"value 解析失败: {exc}") from exc


def validate_filter_config(filter_config: Any) -> Tuple[List[Dict[str, Any]], Any]:
    """校验并规范化 filter_config。

    对 conditions 逐条校验格式与类型约束，对 expression 进行语法解析，
    并检查表达式中引用的 condition_id 是否全部已定义。

    Args:
        filter_config: 原始过滤配置对象。

    Returns:
        (规范化后的条件列表, 表达式 AST)。

    Raises:
        ValueError: 配置不合法。
    """
    if not isinstance(filter_config, dict):
        raise ValueError("filter_config 必须为对象")

    conditions = filter_config.get("conditions")
    expression = filter_config.get("expression")

    if not isinstance(conditions, list) or not conditions:
        raise ValueError("filter_config.conditions 必须为非空数组")
    if not isinstance(expression, str) or not expression.strip():
        raise ValueError("filter_config.expression 必须为非空字符串")

    condition_map: Dict[str, Dict[str, Any]] = {}
    normalized_conditions: List[Dict[str, Any]] = []

    for index, condition in enumerate(conditions):
        if not isinstance(condition, dict):
            raise ValueError(f"conditions[{index}] 必须为对象")

        condition_id = condition.get("condition_id")
        field = condition.get("field")
        operator_name = condition.get("operator")
        value_type = condition.get("value_type")
        value = condition.get("value", "")

        if not isinstance(condition_id, str) or not _CONDITION_ID_RE.match(condition_id):
            raise ValueError(f"conditions[{index}].condition_id 非法")
        # condition_id 不能与表达式保留字冲突，否则解析时会被当作关键字
        if condition_id.upper() in _EXPRESSION_RESERVED_WORDS:
            raise ValueError(
                f"conditions[{index}].condition_id 不能使用保留字: {condition_id}"
            )
        if condition_id in condition_map:
            raise ValueError(f"condition_id 重复: {condition_id}")
        if not isinstance(operator_name, str) or not operator_name:
            raise ValueError(f"conditions[{index}].operator 必填")
        if operator_name not in _SUPPORTED_OPERATORS:
            raise ValueError(f"不支持的 operator: {operator_name}")
        if not isinstance(field, str) or not field.strip():
            raise ValueError(f"conditions[{index}].field 必填")

        _parse_field_path(field)

        parsed_value = None
        if operator_name not in {"exists", "not_exists"}:
            if not isinstance(value_type, str):
                raise ValueError(f"conditions[{index}].value_type 必填")
            parsed_value = _parse_typed_value(value_type, value)
            _validate_operator_value_type(operator_name, value_type)
        else:
            if value_type not in (None, "", *_VALID_VALUE_TYPES):
                raise ValueError(f"conditions[{index}].value_type 非法")

        normalized = {
            "condition_id": condition_id,
            "field": field,
            "operator": operator_name,
            "value_type": value_type,
            "value": value,
            "parsed_value": parsed_value,
        }
        normalized_conditions.append(normalized)
        condition_map[condition_id] = normalized

    expression_ast = parse_expression(expression)
    referenced_ids = _collect_condition_ids(expression_ast)
    unknown_ids = sorted(referenced_ids - set(condition_map.keys()))
    if unknown_ids:
        raise ValueError(f"expression 引用了未定义的 condition_id: {', '.join(unknown_ids)}")

    return normalized_conditions, expression_ast


def _validate_operator_value_type(operator_name: str, value_type: str) -> None:
    """校验操作符与 value_type 的兼容性。"""
    if operator_name in {">", ">=", "<", "<="} and value_type not in {"integer", "float"}:
        raise ValueError(f"operator {operator_name} 不支持 value_type={value_type}")
    if operator_name in {"==", "!="} and value_type not in {"string", "integer", "float", "boolean"}:
        raise ValueError(f"operator {operator_name} 不支持 value_type={value_type}")
    if operator_name in {"in", "not_in"} and value_type != "array":
        raise ValueError(f"operator {operator_name} 仅支持 value_type=array")
    if operator_name in {"contains", "not_contains"} and value_type not in {"string", "integer", "float", "boolean"}:
        raise ValueError(f"operator {operator_name} 仅支持标量 value_type")


def _collect_condition_ids(node: Any) -> set[str]:
    """递归收集表达式 AST 中引用的所有 condition_id。"""
    if isinstance(node, ConditionRefNode):
        return {node.condition_id}
    if isinstance(node, NotNode):
        return _collect_condition_ids(node.child)
    if isinstance(node, (AndNode, OrNode)):
        return _collect_condition_ids(node.left) | _collect_condition_ids(node.right)
    return set()


def _evaluate_condition(doc: Dict[str, Any], condition: Dict[str, Any]) -> bool:
    """对单个文档求值单个条件。

    当文档字段类型与期望类型不兼容（如字符串和数值做大小比较）时，
    视为条件不满足而非抛出异常，避免单条数据的类型问题导致整体过滤中断。
    """
    exists, doc_value = _resolve_field_value(doc, condition["field"])
    operator_name = condition["operator"]
    expected = condition["parsed_value"]

    if operator_name == "exists":
        return exists
    if operator_name == "not_exists":
        return not exists
    if not exists:
        return False

    try:
        if operator_name in _COMPARATORS:
            return _COMPARATORS[operator_name](doc_value, expected)
        if operator_name == "in":
            return doc_value in expected
        if operator_name == "not_in":
            return doc_value not in expected
        if operator_name == "contains":
            if isinstance(doc_value, str) and isinstance(expected, str):
                return expected in doc_value
            if isinstance(doc_value, list):
                return expected in doc_value
            return False
        if operator_name == "not_contains":
            if isinstance(doc_value, str) and isinstance(expected, str):
                return expected not in doc_value
            if isinstance(doc_value, list):
                return expected not in doc_value
            return False
    except TypeError:
        logger.debug(
            "条件 %s 比较时类型不兼容 (doc_value=%r, expected=%r)，视为不匹配",
            condition["condition_id"], doc_value, expected,
        )
        return False

    raise ValueError(f"不支持的 operator: {operator_name}")


def _evaluate_expression_ast(node: Any, condition_results: Dict[str, bool]) -> bool:
    """递归求值表达式 AST，根据各条件的布尔结果计算最终过滤结果。"""
    if isinstance(node, ConditionRefNode):
        return condition_results[node.condition_id]
    if isinstance(node, NotNode):
        return not _evaluate_expression_ast(node.child, condition_results)
    if isinstance(node, AndNode):
        left = _evaluate_expression_ast(node.left, condition_results)
        return left and _evaluate_expression_ast(node.right, condition_results)
    if isinstance(node, OrNode):
        left = _evaluate_expression_ast(node.left, condition_results)
        return left or _evaluate_expression_ast(node.right, condition_results)
    raise ValueError("无效的表达式节点")


def execute_filter(
    input_docs: List[Dict[str, Any]],
    conditions: List[Dict[str, Any]],
    expression_ast: Any,
) -> Dict[str, str]:
    """执行过滤，将文档分为命中和未命中两组。

    Args:
        input_docs: 待过滤的文档列表。
        conditions: 经 validate_filter_config 规范化后的条件列表。
        expression_ast: 经 parse_expression 生成的表达式 AST。

    Returns:
        包含 ``filtered_docs`` 和 ``unfiltered_docs`` 两个 JSON 字符串的字典。
    """
    logger.info("=== [generic_filter] 开始执行过滤 ===")
    logger.info(f"待过滤文档数量: {len(input_docs)}")

    filtered_docs: List[Dict[str, Any]] = []
    unfiltered_docs: List[Dict[str, Any]] = []

    for doc in input_docs:
        condition_results = {
            condition["condition_id"]: _evaluate_condition(doc, condition)
            for condition in conditions
        }
        if _evaluate_expression_ast(expression_ast, condition_results):
            filtered_docs.append(doc)
        else:
            unfiltered_docs.append(doc)

    logger.info(f"过滤完成: 命中 {len(filtered_docs)} 条, 未命中 {len(unfiltered_docs)} 条")

    return {
        "filtered_docs": json.dumps(filtered_docs, ensure_ascii=False),
        "unfiltered_docs": json.dumps(unfiltered_docs, ensure_ascii=False),
    }
