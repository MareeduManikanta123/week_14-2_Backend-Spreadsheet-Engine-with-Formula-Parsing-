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


# ---------- additional edge-case tests ----------

def test_invalid_formula_parse_produces_ref_error() -> None:
    """Cells whose formula cannot be parsed must yield #REF!, not the raw string."""
    sheet = SpreadsheetSheet()
    sheet.set_cell("A1", "=@@@")
    assert sheet.get_cell("A1") == REF_ERROR


def test_invalid_formula_stays_ref_error_after_neighbour_changes() -> None:
    """#REF! from a bad parse must persist even when other cells are updated."""
    sheet = SpreadsheetSheet()
    sheet.set_cell("A1", "=@@@")
    sheet.set_cell("B1", 5)          # triggers _recalculate_all again
    assert sheet.get_cell("A1") == REF_ERROR


def test_float_arithmetic_produces_float() -> None:
    sheet = SpreadsheetSheet()
    sheet.set_cell("A1", 1)
    sheet.set_cell("B1", 2)
    sheet.set_cell("C1", "=A1/B1")
    assert sheet.get_cell("C1") == 0.5
    assert isinstance(sheet.get_cell("C1"), float)


def test_integer_result_normalised_to_int() -> None:
    sheet = SpreadsheetSheet()
    sheet.set_cell("A1", 6)
    sheet.set_cell("B1", 3)
    sheet.set_cell("C1", "=A1/B1")
    result = sheet.get_cell("C1")
    assert result == 2
    assert isinstance(result, int)


def test_fix_cycle_by_overwriting_one_cell() -> None:
    """Replacing one cell in a cycle with a plain value must resolve the cycle."""
    sheet = SpreadsheetSheet()
    sheet.set_cell("A1", "=B1")
    sheet.set_cell("B1", "=A1")
    assert sheet.get_cell("A1") == CYCLE_ERROR
    assert sheet.get_cell("B1") == CYCLE_ERROR

    sheet.set_cell("B1", 42)          # break the cycle
    assert sheet.get_cell("B1") == 42
    assert sheet.get_cell("A1") == 42


def test_overwrite_formula_with_plain_value() -> None:
    sheet = SpreadsheetSheet()
    sheet.set_cell("A1", 10)
    sheet.set_cell("B1", "=A1*2")
    assert sheet.get_cell("B1") == 20

    sheet.set_cell("B1", 99)          # replace formula with literal
    assert sheet.get_cell("B1") == 99

    sheet.set_cell("A1", 50)          # B1 must no longer depend on A1
    assert sheet.get_cell("B1") == 99


def test_multiple_sheets_are_independent() -> None:
    from app.engine import SpreadsheetEngine
    engine = SpreadsheetEngine()
    engine.set_cell("sheet1", "A1", 1)
    engine.set_cell("sheet2", "A1", 2)
    assert engine.get_cell("sheet1", "A1") == 1
    assert engine.get_cell("sheet2", "A1") == 2


def test_deep_dependency_chain_recalculates_fully() -> None:
    """A chain A→B→C→D→E must all recompute when A changes."""
    sheet = SpreadsheetSheet()
    sheet.set_cell("A1", 1)
    sheet.set_cell("B1", "=A1+1")
    sheet.set_cell("C1", "=B1+1")
    sheet.set_cell("D1", "=C1+1")
    sheet.set_cell("E1", "=D1+1")
    assert sheet.get_cell("E1") == 5

    sheet.set_cell("A1", 10)
    assert sheet.get_cell("B1") == 11
    assert sheet.get_cell("C1") == 12
    assert sheet.get_cell("D1") == 13
    assert sheet.get_cell("E1") == 14


def test_unset_cell_raises_key_error() -> None:
    sheet = SpreadsheetSheet()
    try:
        sheet.get_cell("Z99")
        assert False, "Expected KeyError"
    except KeyError:
        assert True


def test_invalid_cell_id_raises_cell_id_error() -> None:
    from app.engine import CellIdError
    sheet = SpreadsheetSheet()
    try:
        sheet.set_cell("invalid", 1)
        assert False, "Expected CellIdError"
    except CellIdError:
        assert True
