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
