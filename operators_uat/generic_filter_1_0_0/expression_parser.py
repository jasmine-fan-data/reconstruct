# -*- coding: utf-8 -*-
"""
布尔表达式解析器

将形如 ``c1 AND (c2 OR NOT c3)`` 的字符串解析为 AST（抽象语法树）。

运算符优先级（从低到高）：OR → AND → NOT。
支持括号改变优先级。标识符即为 condition_id 引用。
"""

from dataclasses import dataclass
from typing import List, Optional, Union


# ── AST 节点定义 ──────────────────────────────────────────────

ASTNode = Union["ConditionRefNode", "NotNode", "AndNode", "OrNode"]


@dataclass(frozen=True)
class Token:
    """词法 token，kind 表示类别，value 表示原始文本。"""
    kind: str
    value: str


@dataclass(frozen=True)
class ConditionRefNode:
    """叶节点，引用一个 condition_id。"""
    condition_id: str


@dataclass(frozen=True)
class NotNode:
    """一元 NOT 节点。"""
    child: ASTNode


@dataclass(frozen=True)
class AndNode:
    """二元 AND 节点，左结合。"""
    left: ASTNode
    right: ASTNode


@dataclass(frozen=True)
class OrNode:
    """二元 OR 节点，左结合。"""
    left: ASTNode
    right: ASTNode


class ExpressionSyntaxError(ValueError):
    """表达式语法错误，继承 ValueError 以便在 main.py 中统一作为参数错误捕获。"""
    pass


# ── 词法分析 ──────────────────────────────────────────────────

def tokenize(expression: str) -> List[Token]:
    """将表达式字符串分割为 token 列表。

    合法 token 包括：LPAREN ``(``, RPAREN ``)``, 关键字 ``AND``/``OR``/``NOT``
    （不区分大小写），以及标识符（condition_id）。

    Raises:
        ExpressionSyntaxError: 遇到非法字符或表达式为空。
    """
    tokens: List[Token] = []
    length = len(expression)
    cursor = 0

    while cursor < length:
        char = expression[cursor]
        if char.isspace():
            cursor += 1
            continue
        if char == "(":
            tokens.append(Token("LPAREN", char))
            cursor += 1
            continue
        if char == ")":
            tokens.append(Token("RPAREN", char))
            cursor += 1
            continue
        if char.isalpha() or char == "_":
            start = cursor
            cursor += 1
            while cursor < length and (expression[cursor].isalnum() or expression[cursor] == "_"):
                cursor += 1
            value = expression[start:cursor]
            upper_value = value.upper()
            if upper_value in {"AND", "OR", "NOT"}:
                tokens.append(Token(upper_value, upper_value))
            else:
                tokens.append(Token("IDENTIFIER", value))
            continue
        raise ExpressionSyntaxError(f"expression 包含非法字符: {char}")

    if not tokens:
        raise ExpressionSyntaxError("expression 不能为空")

    return tokens


# ── 语法分析（递归下降） ──────────────────────────────────────

class Parser:
    """递归下降解析器，将 token 流转换为 AST。

    文法（优先级从低到高）::

        or_expr   := and_expr ( 'OR' and_expr )*
        and_expr  := not_expr ( 'AND' not_expr )*
        not_expr  := 'NOT' not_expr | primary
        primary   := IDENTIFIER | '(' or_expr ')'
    """

    def __init__(self, tokens: List[Token]):
        self.tokens = tokens
        self.index = 0

    def current(self) -> Optional[Token]:
        if self.index >= len(self.tokens):
            return None
        return self.tokens[self.index]

    def consume(self, expected_kind: str) -> Token:
        """消费当前 token，kind 不匹配时报错。"""
        token = self.current()
        if token is None or token.kind != expected_kind:
            found = token.kind if token else "EOF"
            raise ExpressionSyntaxError(f"expression 语法错误，期望 {expected_kind}，实际 {found}")
        self.index += 1
        return token

    def parse(self) -> ASTNode:
        """入口：解析完整表达式，确保消费所有 token。"""
        node = self.parse_or_expr()
        if self.current() is not None:
            raise ExpressionSyntaxError(f"expression 存在多余 token: {self.current().value}")
        return node

    def parse_or_expr(self) -> ASTNode:
        node = self.parse_and_expr()
        while self.current() and self.current().kind == "OR":
            self.consume("OR")
            node = OrNode(node, self.parse_and_expr())
        return node

    def parse_and_expr(self) -> ASTNode:
        node = self.parse_not_expr()
        while self.current() and self.current().kind == "AND":
            self.consume("AND")
            node = AndNode(node, self.parse_not_expr())
        return node

    def parse_not_expr(self) -> ASTNode:
        if self.current() and self.current().kind == "NOT":
            self.consume("NOT")
            return NotNode(self.parse_not_expr())
        return self.parse_primary()

    def parse_primary(self) -> ASTNode:
        token = self.current()
        if token is None:
            raise ExpressionSyntaxError("expression 提前结束，缺少操作数")
        if token.kind == "IDENTIFIER":
            self.consume("IDENTIFIER")
            return ConditionRefNode(token.value)
        if token.kind == "LPAREN":
            self.consume("LPAREN")
            node = self.parse_or_expr()
            self.consume("RPAREN")
            return node
        raise ExpressionSyntaxError(f"expression 语法错误，位置 {token.value} 不合法")


def parse_expression(expression: str) -> ASTNode:
    """将布尔表达式字符串解析为 AST。

    Args:
        expression: 表达式字符串，如 ``c1 AND (c2 OR NOT c3)``。

    Returns:
        AST 根节点。

    Raises:
        ExpressionSyntaxError: 表达式语法错误。
    """
    tokens = tokenize(expression)
    return Parser(tokens).parse()
