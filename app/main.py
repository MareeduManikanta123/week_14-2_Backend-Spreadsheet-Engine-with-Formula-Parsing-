from __future__ import annotations

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel

from app.engine import CellIdError, SpreadsheetEngine


class SetCellRequest(BaseModel):
    value: int | float | str


app = FastAPI(title="Spreadsheet Engine API")
engine = SpreadsheetEngine()


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "healthy"}


@app.put("/api/sheets/{sheet_id}/cells/{cell_id}")
def set_cell(sheet_id: str, cell_id: str, payload: SetCellRequest) -> dict[str, int | float | str]:
    try:
        value = engine.set_cell(sheet_id=sheet_id, cell_id=cell_id, value=payload.value)
    except CellIdError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return {"value": value}


@app.get("/api/sheets/{sheet_id}/cells/{cell_id}")
def get_cell(sheet_id: str, cell_id: str) -> dict[str, int | float | str]:
    try:
        value = engine.get_cell(sheet_id=sheet_id, cell_id=cell_id)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail="Cell not found") from exc
    return {"value": value}
