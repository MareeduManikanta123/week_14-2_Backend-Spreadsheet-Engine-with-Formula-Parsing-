from __future__ import annotations

from collections import defaultdict, deque
from dataclasses import dataclass, field
from typing import Any, Dict, Iterable, Set

from app.parser import (
    AstNode,
    BinaryOpNode,
    CellRefNode,
    FormulaParseError,
    NumberNode,
    UnaryOpNode,
    parse_formula,
)


DIV_ZERO_ERROR = "#DIV/0!"
REF_ERROR = "#REF!"
CYCLE_ERROR = "#CYCLE!"
ERROR_VALUES = {DIV_ZERO_ERROR, REF_ERROR, CYCLE_ERROR}


@dataclass
class Cell:
    raw_input: Any
    is_formula: bool = False
    ast: AstNode | None = None
    dependencies: Set[str] = field(default_factory=set)
    computed_value: Any = None


class CellIdError(ValueError):
    pass


class SpreadsheetSheet:
    def __init__(self) -> None:
        self.cells: Dict[str, Cell] = {}
        self.dependents: Dict[str, Set[str]] = defaultdict(set)
        self.dependencies: Dict[str, Set[str]] = defaultdict(set)

    def set_cell(self, cell_id: str, value: Any) -> Any:
        if not self._is_valid_cell_id(cell_id):
            raise CellIdError("Invalid cell ID")

        old_dependencies = set()
        if cell_id in self.cells:
            old_dependencies = set(self.cells[cell_id].dependencies)

        if isinstance(value, str) and value.startswith("="):
            expression = value[1:].strip()
            try:
                ast, deps = parse_formula(expression)
                cell = Cell(raw_input=value, is_formula=True, ast=ast, dependencies=deps)
            except FormulaParseError:
                # Treat unparseable formula as a formula with no AST so that
                # _recalculate_all evaluates it (via _evaluate_ast(None) → REF_ERROR)
                # instead of overwriting computed_value with the raw formula string.
                cell = Cell(raw_input=value, is_formula=True, ast=None, dependencies=set())
        else:
            cell = Cell(raw_input=value, is_formula=False, computed_value=value)

        self.cells[cell_id] = cell

        for dep in old_dependencies:
            self.dependents[dep].discard(cell_id)

        self.dependencies[cell_id] = set(cell.dependencies)
        for dep in cell.dependencies:
            self.dependents[dep].add(cell_id)

        self._recalculate_all()
        return self.cells[cell_id].computed_value

    def get_cell(self, cell_id: str) -> Any:
        if cell_id not in self.cells:
            raise KeyError(cell_id)
        return self.cells[cell_id].computed_value

    def _recalculate_all(self) -> None:
        cycle_nodes = self._find_cycle_nodes()

        for cell_id, cell in self.cells.items():
            if cell_id in cycle_nodes:
                cell.computed_value = CYCLE_ERROR
            elif not cell.is_formula:
                cell.computed_value = cell.raw_input
            else:
                cell.computed_value = None

        indegree: Dict[str, int] = {}
        non_cycle_nodes = set(self.cells.keys()) - cycle_nodes
        for node in non_cycle_nodes:
            indegree[node] = 0

        for node in non_cycle_nodes:
            for dep in self.dependencies.get(node, set()):
                if dep in non_cycle_nodes:
                    indegree[node] += 1

        queue = deque([node for node in non_cycle_nodes if indegree[node] == 0])

        while queue:
            node = queue.popleft()
            cell = self.cells[node]

            if cell.is_formula:
                cell.computed_value = self._evaluate_ast(cell.ast)

            for dependent in self.dependents.get(node, set()):
                if dependent in indegree:
                    indegree[dependent] -= 1
                    if indegree[dependent] == 0:
                        queue.append(dependent)

    def _evaluate_ast(self, node: AstNode | None) -> Any:
        if node is None:
            return REF_ERROR

        if isinstance(node, NumberNode):
            return self._normalize_number(node.value)

        if isinstance(node, CellRefNode):
            ref = node.cell_id
            if ref not in self.cells:
                return REF_ERROR
            ref_value = self.cells[ref].computed_value
            if isinstance(ref_value, str) and ref_value in ERROR_VALUES:
                return ref_value
            if not isinstance(ref_value, (int, float)):
                return REF_ERROR
            return ref_value

        if isinstance(node, UnaryOpNode):
            val = self._evaluate_ast(node.operand)
            if self._is_error(val):
                return val
            if node.op == "+":
                return val
            return self._normalize_number(-float(val))

        if isinstance(node, BinaryOpNode):
            left = self._evaluate_ast(node.left)
            if self._is_error(left):
                return left
            right = self._evaluate_ast(node.right)
            if self._is_error(right):
                return right

            left_num = float(left)
            right_num = float(right)

            if node.op == "+":
                return self._normalize_number(left_num + right_num)
            if node.op == "-":
                return self._normalize_number(left_num - right_num)
            if node.op == "*":
                return self._normalize_number(left_num * right_num)
            if node.op == "/":
                if right_num == 0:
                    return DIV_ZERO_ERROR
                return self._normalize_number(left_num / right_num)

        return REF_ERROR

    @staticmethod
    def _is_error(value: Any) -> bool:
        return isinstance(value, str) and value in ERROR_VALUES

    @staticmethod
    def _normalize_number(value: float) -> int | float:
        if value.is_integer():
            return int(value)
        return value

    def _find_cycle_nodes(self) -> Set[str]:
        index = 0
        stack: list[str] = []
        on_stack: Set[str] = set()
        indices: Dict[str, int] = {}
        lowlinks: Dict[str, int] = {}
        cycle_nodes: Set[str] = set()

        def strong_connect(node: str) -> None:
            nonlocal index
            indices[node] = index
            lowlinks[node] = index
            index += 1
            stack.append(node)
            on_stack.add(node)

            for dependent in self.dependents.get(node, set()):
                if dependent not in self.cells:
                    continue
                if dependent not in indices:
                    strong_connect(dependent)
                    lowlinks[node] = min(lowlinks[node], lowlinks[dependent])
                elif dependent in on_stack:
                    lowlinks[node] = min(lowlinks[node], indices[dependent])

            if lowlinks[node] == indices[node]:
                component: list[str] = []
                while True:
                    current = stack.pop()
                    on_stack.remove(current)
                    component.append(current)
                    if current == node:
                        break

                if len(component) > 1:
                    cycle_nodes.update(component)
                elif component[0] in self.dependents.get(component[0], set()):
                    cycle_nodes.add(component[0])

        for node in self.cells:
            if node not in indices:
                strong_connect(node)

        return cycle_nodes

    @staticmethod
    def _is_valid_cell_id(cell_id: str) -> bool:
        if not cell_id:
            return False
        pivot = 0
        while pivot < len(cell_id) and "A" <= cell_id[pivot] <= "Z":
            pivot += 1
        if pivot == 0 or pivot == len(cell_id):
            return False
        row = cell_id[pivot:]
        return row.isdigit()


class SpreadsheetEngine:
    def __init__(self) -> None:
        self.sheets: Dict[str, SpreadsheetSheet] = {}

    def set_cell(self, sheet_id: str, cell_id: str, value: Any) -> Any:
        sheet = self.sheets.setdefault(sheet_id, SpreadsheetSheet())
        return sheet.set_cell(cell_id, value)

    def get_cell(self, sheet_id: str, cell_id: str) -> Any:
        if sheet_id not in self.sheets:
            raise KeyError(sheet_id)
        return self.sheets[sheet_id].get_cell(cell_id)
