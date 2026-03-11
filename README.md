# Backend Spreadsheet Engine with Formula Support

This project implements a REST API for an in-memory spreadsheet engine. It supports:

- Raw values (numbers and strings)
- Arithmetic formulas beginning with `=`
- Cell references (for example `=A1+B1`)
- Dependency tracking with a directed graph
- Cycle detection (`#CYCLE!`)
- Error handling and propagation (`#DIV/0!`, `#REF!`)

## Tech Stack

- Python 3.12
- FastAPI
- Uvicorn
- Pytest
- Docker and Docker Compose

## Project Structure

```text
.
├── app/
│   ├── engine.py        # Dependency graph, cycle detection, recomputation
│   ├── main.py          # FastAPI routes
│   └── parser.py        # Recursive descent parser and AST
├── tests/
│   └── test_api.py
├── Dockerfile
├── Makefile
├── postman_collection.json
├── .github/workflows/ci.yml
├── docker-compose.yml
├── .env.example
└── requirements.txt
```

## API Endpoints

### Health Check

- `GET /health`
- Response:

```json
{
  "status": "healthy"
}
```

### Set Cell

- `PUT /api/sheets/{sheet_id}/cells/{cell_id}`
- Body:

```json
{
  "value": "=A1+B1"
}
```

### Get Cell

- `GET /api/sheets/{sheet_id}/cells/{cell_id}`
- Response:

```json
{
  "value": 30
}
```

## Cell ID Format

Cell IDs must match: uppercase letters + digits (`A1`, `B2`, `AZ100`).

## Error Behavior

- `#DIV/0!`: Division by zero
- `#REF!`: Invalid/missing reference or invalid formula operand
- `#CYCLE!`: Circular dependency detected

Errors propagate to dependent formulas.

## Run with Docker Compose

1. Create `.env` from `.env.example`.
2. Start service:

```bash
docker-compose up --build -d
```

3. Verify container health:

```bash
docker-compose ps
```

4. Stop service:

```bash
docker-compose down
```

## Run Locally (without Docker)

1. Create and activate a virtual environment.
2. Install dependencies:

```bash
pip install -r requirements.txt
```

3. Start API:

```bash
uvicorn app.main:app --host 0.0.0.0 --port 8080
```

## Quick Verification with curl

```bash
curl http://localhost:8080/health

curl -X PUT http://localhost:8080/api/sheets/test_sheet/cells/A1 \
  -H "Content-Type: application/json" \
  -d '{"value": 10}'

curl -X PUT http://localhost:8080/api/sheets/test_sheet/cells/B1 \
  -H "Content-Type: application/json" \
  -d '{"value": 20}'

curl -X PUT http://localhost:8080/api/sheets/test_sheet/cells/C1 \
  -H "Content-Type: application/json" \
  -d '{"value": "=A1+B1"}'

curl http://localhost:8080/api/sheets/test_sheet/cells/C1
```

## Testing

Run unit/integration tests:

```bash
pytest -q
```

The tests cover all required behaviors from the assignment, including:

- Health endpoint
- Raw value set/get
- Formula parsing and evaluation
- Dependency-based recalculation
- Division by zero
- Missing references
- Direct and transitive cycle detection
- Error propagation
- 404 for unknown cells

Additional engine-level tests are included for parser edge cases and cycle internals.

## Postman Collection

Import `postman_collection.json` into Postman.

The collection includes all required verification scenarios:

- Health endpoint
- Set/get raw value
- Formula without references
- Formula with references
- Recalculation after source update
- Division by zero (`#DIV/0!`)
- Missing reference (`#REF!`)
- Direct cycle (`#CYCLE!`)
- Transitive cycle (`#CYCLE!`)
- Error propagation
- Unknown cell (`404`)

Set collection variable `baseUrl` if your port is different.

## Makefile Commands

Use these helper commands:

```bash
make up
make test
make down
make logs
```

## CI Pipeline

GitHub Actions workflow at `.github/workflows/ci.yml` runs on push and pull requests and performs:

1. Python dependency installation
2. `pytest` execution
3. Docker image build validation
```
