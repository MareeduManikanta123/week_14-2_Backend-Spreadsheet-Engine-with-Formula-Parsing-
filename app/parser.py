from __future__ import annotations

from dataclasses import dataclass
import re
from typing import List, Set, Tuple


CELL_REF_RE = re.compile(r"[A-Z]+[0-9]+")
TOKEN_RE = re.compile(r"\s*(?:(\d+(?:\.\d+)?)|([A-Z]+[0-9]+)|([+\-*/()]))")


@dataclass(frozen=True)
class NumberNode:
    value: float


@dataclass(frozen=True)
class CellRefNode:
    cell_id: str


@dataclass(frozen=True)
class UnaryOpNode:
    op: str
    operand: "AstNode"


@dataclass(frozen=True)
class BinaryOpNode:
    op: str
    left: "AstNode"
    right: "AstNode"


AstNode = NumberNode | CellRefNode | UnaryOpNode | BinaryOpNode


class FormulaParseError(ValueError):
    pass


class FormulaParser:
    def __init__(self, expression: str) -> None:
        self.tokens = self._tokenize(expression)
        self.index = 0

    @staticmethod
    def _tokenize(text: str) -> List[str]:
        tokens: List[str] = []
        pos = 0
        while pos < len(text):
            match = TOKEN_RE.match(text, pos)
            if not match:
                raise FormulaParseError(f"Invalid token near position {pos}")
            token = match.group(1) or match.group(2) or match.group(3)
            if token is None:
                raise FormulaParseError("Failed to parse token")
            tokens.append(token)
            pos = match.end()
        return tokens

    def parse(self) -> AstNode:
        if not self.tokens:
            raise FormulaParseError("Formula is empty")
        node = self._parse_expression()
        if self.index != len(self.tokens):
            raise FormulaParseError("Unexpected trailing tokens")
        return node

    def _current(self) -> str | None:
        if self.index >= len(self.tokens):
            return None
        return self.tokens[self.index]

    def _eat(self, expected: str | None = None) -> str:
        token = self._current()
        if token is None:
            raise FormulaParseError("Unexpected end of formula")
        if expected is not None and token != expected:
            raise FormulaParseError(f"Expected '{expected}' but got '{token}'")
        self.index += 1
        return token

    def _parse_expression(self) -> AstNode:
        node = self._parse_term()
        while self._current() in {"+", "-"}:
            op = self._eat()
            right = self._parse_term()
            node = BinaryOpNode(op=op, left=node, right=right)
        return node

    def _parse_term(self) -> AstNode:
        node = self._parse_factor()
        while self._current() in {"*", "/"}:
            op = self._eat()
            right = self._parse_factor()
            node = BinaryOpNode(op=op, left=node, right=right)
        return node

    def _parse_factor(self) -> AstNode:
        current = self._current()
        if current is None:
            raise FormulaParseError("Unexpected end of formula")

        if current == "(":
            self._eat("(")
            node = self._parse_expression()
            self._eat(")")
            return node

        if current in {"+", "-"}:
            op = self._eat()
            operand = self._parse_factor()
            return UnaryOpNode(op=op, operand=operand)

        if CELL_REF_RE.fullmatch(current):
            self._eat()
            return CellRefNode(cell_id=current)

        try:
            value = float(current)
            self._eat()
            return NumberNode(value=value)
        except ValueError as exc:
            raise FormulaParseError(f"Unexpected token: {current}") from exc


def parse_formula(formula: str) -> Tuple[AstNode, Set[str]]:
    parser = FormulaParser(formula)
    ast = parser.parse()
    deps: Set[str] = set()

    def walk(node: AstNode) -> None:
        if isinstance(node, CellRefNode):
            deps.add(node.cell_id)
        elif isinstance(node, UnaryOpNode):
            walk(node.operand)
        elif isinstance(node, BinaryOpNode):
            walk(node.left)
            walk(node.right)

    walk(ast)
    return ast, deps
