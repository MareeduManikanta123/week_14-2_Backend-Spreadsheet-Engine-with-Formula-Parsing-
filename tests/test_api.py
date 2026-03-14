from fastapi.testclient import TestClient


def test_health_endpoint(client: TestClient) -> None:
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "healthy"}


def test_set_and_get_simple_value(client: TestClient) -> None:
    response = client.put("/api/sheets/test_sheet/cells/A1", json={"value": 123})
    assert response.status_code == 200
    response = client.get("/api/sheets/test_sheet/cells/A1")
    assert response.status_code == 200
    assert response.json() == {"value": 123}


def test_formula_without_references(client: TestClient) -> None:
    client.put("/api/sheets/test_sheet/cells/B1", json={"value": "=(10 + 5) * 2"})
    response = client.get("/api/sheets/test_sheet/cells/B1")
    assert response.status_code == 200
    assert response.json() == {"value": 30}


def test_formula_with_references(client: TestClient) -> None:
    client.put("/api/sheets/test_sheet/cells/A1", json={"value": 10})
    client.put("/api/sheets/test_sheet/cells/B1", json={"value": 20})
    client.put("/api/sheets/test_sheet/cells/C1", json={"value": "=A1+B1"})
    response = client.get("/api/sheets/test_sheet/cells/C1")
    assert response.status_code == 200
    assert response.json() == {"value": 30}


def test_recalculation_after_update(client: TestClient) -> None:
    client.put("/api/sheets/test_sheet/cells/A1", json={"value": 10})
    client.put("/api/sheets/test_sheet/cells/B1", json={"value": 20})
    client.put("/api/sheets/test_sheet/cells/C1", json={"value": "=A1+B1"})

    client.put("/api/sheets/test_sheet/cells/A1", json={"value": 15})
    response = client.get("/api/sheets/test_sheet/cells/C1")
    assert response.status_code == 200
    assert response.json() == {"value": 35}


def test_division_by_zero(client: TestClient) -> None:
    client.put("/api/sheets/test_sheet/cells/A1", json={"value": 10})
    client.put("/api/sheets/test_sheet/cells/B1", json={"value": 0})
    client.put("/api/sheets/test_sheet/cells/C1", json={"value": "=A1/B1"})

    response = client.get("/api/sheets/test_sheet/cells/C1")
    assert response.status_code == 200
    assert response.json() == {"value": "#DIV/0!"}


def test_ref_error_for_missing_cell(client: TestClient) -> None:
    client.put("/api/sheets/test_sheet/cells/A1", json={"value": "=Z99+1"})
    response = client.get("/api/sheets/test_sheet/cells/A1")
    assert response.status_code == 200
    assert response.json() == {"value": "#REF!"}


def test_direct_cycle_detection(client: TestClient) -> None:
    client.put("/api/sheets/test_sheet/cells/A1", json={"value": "=B1"})
    client.put("/api/sheets/test_sheet/cells/B1", json={"value": "=A1"})

    a_res = client.get("/api/sheets/test_sheet/cells/A1")
    b_res = client.get("/api/sheets/test_sheet/cells/B1")

    assert a_res.json() == {"value": "#CYCLE!"}
    assert b_res.json() == {"value": "#CYCLE!"}


def test_transitive_cycle_detection(client: TestClient) -> None:
    client.put("/api/sheets/test_sheet/cells/C1", json={"value": "=D1"})
    client.put("/api/sheets/test_sheet/cells/D1", json={"value": "=E1"})
    client.put("/api/sheets/test_sheet/cells/E1", json={"value": "=C1"})

    c_res = client.get("/api/sheets/test_sheet/cells/C1")
    d_res = client.get("/api/sheets/test_sheet/cells/D1")
    e_res = client.get("/api/sheets/test_sheet/cells/E1")

    assert c_res.json() == {"value": "#CYCLE!"}
    assert d_res.json() == {"value": "#CYCLE!"}
    assert e_res.json() == {"value": "#CYCLE!"}


def test_error_propagation(client: TestClient) -> None:
    client.put("/api/sheets/test_sheet/cells/A1", json={"value": 10})
    client.put("/api/sheets/test_sheet/cells/B1", json={"value": 0})
    client.put("/api/sheets/test_sheet/cells/C1", json={"value": "=A1/B1"})
    client.put("/api/sheets/test_sheet/cells/D1", json={"value": "=C1*2"})

    response = client.get("/api/sheets/test_sheet/cells/D1")
    assert response.status_code == 200
    assert response.json() == {"value": "#DIV/0!"}


def test_get_unknown_cell_returns_404(client: TestClient) -> None:
    response = client.get("/api/sheets/unknown/cells/A1")
    assert response.status_code == 404


# ---------- additional edge-case tests ----------

def test_invalid_cell_id_returns_400(client: TestClient) -> None:
    """Cell IDs that don't match the COL+ROW pattern must be rejected with 400."""
    response = client.put("/api/sheets/test_sheet/cells/invalid", json={"value": 1})
    assert response.status_code == 400


def test_float_value_round_trip(client: TestClient) -> None:
    client.put("/api/sheets/test_sheet/cells/A1", json={"value": 3.14})
    response = client.get("/api/sheets/test_sheet/cells/A1")
    assert response.status_code == 200
    assert response.json() == {"value": 3.14}


def test_formula_float_result(client: TestClient) -> None:
    client.put("/api/sheets/test_sheet/cells/A1", json={"value": 1})
    client.put("/api/sheets/test_sheet/cells/B1", json={"value": 2})
    client.put("/api/sheets/test_sheet/cells/C1", json={"value": "=A1/B1"})
    response = client.get("/api/sheets/test_sheet/cells/C1")
    assert response.status_code == 200
    assert response.json() == {"value": 0.5}


def test_invalid_formula_returns_ref_error(client: TestClient) -> None:
    """Formulas that fail to parse must return #REF!, not the raw formula string."""
    client.put("/api/sheets/test_sheet/cells/A1", json={"value": "=@@@"})
    response = client.get("/api/sheets/test_sheet/cells/A1")
    assert response.status_code == 200
    assert response.json() == {"value": "#REF!"}


def test_fix_cycle_via_api(client: TestClient) -> None:
    """Overwriting one cell in a cycle with a plain value resolves the cycle."""
    client.put("/api/sheets/test_sheet/cells/A1", json={"value": "=B1"})
    client.put("/api/sheets/test_sheet/cells/B1", json={"value": "=A1"})
    assert client.get("/api/sheets/test_sheet/cells/A1").json() == {"value": "#CYCLE!"}

    client.put("/api/sheets/test_sheet/cells/B1", json={"value": 7})
    assert client.get("/api/sheets/test_sheet/cells/B1").json() == {"value": 7}
    assert client.get("/api/sheets/test_sheet/cells/A1").json() == {"value": 7}


def test_multiple_sheets_are_independent(client: TestClient) -> None:
    client.put("/api/sheets/sheet1/cells/A1", json={"value": 100})
    client.put("/api/sheets/sheet2/cells/A1", json={"value": 200})
    assert client.get("/api/sheets/sheet1/cells/A1").json() == {"value": 100}
    assert client.get("/api/sheets/sheet2/cells/A1").json() == {"value": 200}


def test_formula_overwrite_with_plain_value(client: TestClient) -> None:
    """Replacing a formula cell with a literal must stop tracking old dependencies."""
    client.put("/api/sheets/test_sheet/cells/A1", json={"value": 5})
    client.put("/api/sheets/test_sheet/cells/B1", json={"value": "=A1*10"})
    assert client.get("/api/sheets/test_sheet/cells/B1").json() == {"value": 50}

    client.put("/api/sheets/test_sheet/cells/B1", json={"value": 99})
    client.put("/api/sheets/test_sheet/cells/A1", json={"value": 100})
    assert client.get("/api/sheets/test_sheet/cells/B1").json() == {"value": 99}


def test_deep_chain_recalculation_via_api(client: TestClient) -> None:
    client.put("/api/sheets/s/cells/A1", json={"value": 1})
    client.put("/api/sheets/s/cells/B1", json={"value": "=A1+1"})
    client.put("/api/sheets/s/cells/C1", json={"value": "=B1+1"})
    client.put("/api/sheets/s/cells/D1", json={"value": "=C1+1"})
    assert client.get("/api/sheets/s/cells/D1").json() == {"value": 4}

    client.put("/api/sheets/s/cells/A1", json={"value": 10})
    assert client.get("/api/sheets/s/cells/D1").json() == {"value": 13}


def test_unset_cell_in_existing_sheet_returns_404(client: TestClient) -> None:
    client.put("/api/sheets/test_sheet/cells/A1", json={"value": 1})
    response = client.get("/api/sheets/test_sheet/cells/Z99")
    assert response.status_code == 404
