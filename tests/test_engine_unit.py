from app.engine import CYCLE_ERROR, DIV_ZERO_ERROR, REF_ERROR, SpreadsheetSheet
from app.parser import BinaryOpNode, FormulaParseError, NumberNode, parse_formula


def test_parser_handles_nested_parentheses_and_precedence() -> None:
    ast, deps = parse_formula("((1 + 2) * (3 - 1)) / 2")
    assert deps == set()
    assert isinstance(ast, BinaryOpNode)


def test_parser_handles_unary_minus() -> None:
    ast, deps = parse_formula("-5 + 2")
    assert deps == set()
    assert isinstance(ast, BinaryOpNode)


def test_parser_extracts_multiple_dependencies() -> None:
    _, deps = parse_formula("A1 + B2 * (C3 - D4)")
    assert deps == {"A1", "B2", "C3", "D4"}


def test_parser_rejects_invalid_token() -> None:
    try:
        parse_formula("A1 + @")
        assert False, "Expected FormulaParseError"
    except FormulaParseError:
        assert True


def test_parser_rejects_unbalanced_parentheses() -> None:
    try:
        parse_formula("(1 + 2")
        assert False, "Expected FormulaParseError"
    except FormulaParseError:
        assert True


def test_sheet_internal_cycle_nodes_detected_for_direct_cycle() -> None:
    sheet = SpreadsheetSheet()
    sheet.set_cell("A1", "=B1")
    sheet.set_cell("B1", "=A1")

    cycle_nodes = sheet._find_cycle_nodes()
    assert cycle_nodes == {"A1", "B1"}
    assert sheet.get_cell("A1") == CYCLE_ERROR
    assert sheet.get_cell("B1") == CYCLE_ERROR


def test_sheet_internal_cycle_nodes_detected_for_transitive_cycle() -> None:
    sheet = SpreadsheetSheet()
    sheet.set_cell("C1", "=D1")
    sheet.set_cell("D1", "=E1")
    sheet.set_cell("E1", "=C1")

    cycle_nodes = sheet._find_cycle_nodes()
    assert cycle_nodes == {"C1", "D1", "E1"}


def test_sheet_reference_to_text_cell_becomes_ref_error() -> None:
    sheet = SpreadsheetSheet()
    sheet.set_cell("A2", "hello")
    sheet.set_cell("B2", "=A2+1")

    assert sheet.get_cell("B2") == REF_ERROR


def test_self_reference_results_in_cycle_error() -> None:
    sheet = SpreadsheetSheet()
    sheet.set_cell("A3", "=A3+1")

    assert sheet.get_cell("A3") == CYCLE_ERROR


def test_deep_error_propagation_chain_keeps_original_error() -> None:
    sheet = SpreadsheetSheet()
    sheet.set_cell("A4", 10)
    sheet.set_cell("B4", 0)
    sheet.set_cell("C4", "=A4/B4")
    sheet.set_cell("D4", "=C4+2")
    sheet.set_cell("E4", "=D4*3")

    assert sheet.get_cell("C4") == DIV_ZERO_ERROR
    assert sheet.get_cell("D4") == DIV_ZERO_ERROR
    assert sheet.get_cell("E4") == DIV_ZERO_ERROR


def test_number_normalization_returns_int_for_whole_results() -> None:
    sheet = SpreadsheetSheet()
    result = sheet._evaluate_ast(NumberNode(10.0))
    assert result == 10
    assert isinstance(result, int)
