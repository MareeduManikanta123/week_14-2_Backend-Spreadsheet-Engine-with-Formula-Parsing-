import pytest
from fastapi.testclient import TestClient

import app.main as main_module
from app.engine import SpreadsheetEngine


@pytest.fixture
def client() -> TestClient:
    """Provide a TestClient backed by a fresh SpreadsheetEngine for each test."""
    main_module.engine = SpreadsheetEngine()
    return TestClient(main_module.app)
