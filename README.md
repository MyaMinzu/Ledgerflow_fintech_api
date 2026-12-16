# LedgerFlow — Open-Source Fintech Ledger API

A portfolio project demonstrating backend engineering concepts used in financial products:
REST APIs, transactional data integrity, double-entry bookkeeping, idempotent transfers,
database persistence, validation, automated tests, and containerised development.

> **Educational demo only.** This is not a real banking system and must not be used to hold,
> move, or process real money. It does not connect to banks or payment networks.

## Features

- Create customer accounts with a three-letter currency code.
- Read account details and calculated balances.
- Transfer funds between accounts in the same currency.
- Record every transfer as a balanced pair of ledger entries (debit + credit).
- Reject insufficient funds, invalid amounts, and cross-currency transfers.
- Idempotency keys prevent duplicate transfers when a client retries a request.
- Database transaction protects both sides of a transfer.
- SQLite for a quick local start; PostgreSQL through Docker Compose.
- Pytest tests for core financial invariants and API behaviour.

## Tech stack

Python 3.11+, FastAPI, SQLAlchemy 2, Pydantic, PostgreSQL, Pytest, Docker.

## Quick start (PyCharm or terminal)

### 1. Create and activate a virtual environment

macOS / Linux:

```bash
python3 -m venv .venv
source .venv/bin/activate
```

Windows:

```powershell
py -m venv .venv
.venv\Scripts\activate
```

### 2. Install dependencies

```bash
python -m pip install --upgrade pip
pip install -r requirements.txt
```

### 3. Run with SQLite

The default database is `sqlite:///./ledgerflow.db`.

```bash
uvicorn app.main:app --reload
```

Open:
- API docs: http://127.0.0.1:8000/docs
- Health: http://127.0.0.1:8000/health

### 4. Run tests

```bash
pytest -q
```

### 5. Run with PostgreSQL (optional)

```bash
docker compose up --build
```

The API will be available at http://127.0.0.1:8000. Stop with `Ctrl+C`; use
`docker compose down` to stop containers.

## Example API workflow

Create two accounts:

```bash
curl -X POST http://127.0.0.1:8000/accounts \
  -H "Content-Type: application/json" \
  -d '{"owner_name":"Aye","currency":"GBP"}'

curl -X POST http://127.0.0.1:8000/accounts \
  -H "Content-Type: application/json" \
  -d '{"owner_name":"Mya","currency":"GBP"}'
```

Use the returned account IDs to transfer funds. For a demo, first create an account,
then use `POST /accounts/{account_id}/deposit` to fund it.

```bash
curl -X POST http://127.0.0.1:8000/accounts/1/deposit \
  -H "Content-Type: application/json" \
  -d '{"amount":"250.00","description":"Initial demo funding"}'
```

Transfer:

```bash
curl -X POST http://127.0.0.1:8000/transfers \
  -H "Content-Type: application/json" \
  -H "Idempotency-Key: demo-transfer-001" \
  -d '{"from_account_id":1,"to_account_id":2,"amount":"25.00","description":"Demo payment"}'
```

Check balances:

```bash
curl http://127.0.0.1:8000/accounts/1
curl http://127.0.0.1:8000/accounts/2
```

## API overview

| Method | Endpoint | Purpose |
|---|---|---|
| GET | `/health` | Health check |
| POST | `/accounts` | Create an account |
| GET | `/accounts/{id}` | Account and balance |
| POST | `/accounts/{id}/deposit` | Demo funding entry |
| POST | `/transfers` | Transfer between accounts |
| GET | `/accounts/{id}/transactions` | Account ledger history |

Interactive OpenAPI documentation is available at `/docs`.

## Financial invariants

1. Amounts use `Decimal`, never binary floating point.
2. Amounts must be greater than zero and have at most two decimal places.
3. Every transfer creates two ledger entries of equal magnitude:
   one debit and one credit.
4. The sum of entries for each transfer is zero.
5. A transfer is committed atomically; a failure must not leave one side posted.
6. Repeating a request with the same idempotency key returns the original transfer
   rather than creating a duplicate.

## Project structure

```text
ledgerflow/
├── app/
│   ├── __init__.py
│   ├── database.py
│   ├── main.py
│   ├── models.py
│   ├── schemas.py
│   └── services.py
├── tests/
│   ├── conftest.py
│   └── test_api.py
├── .env.example
├── .gitignore
├── Dockerfile
├── docker-compose.yml
├── requirements.txt
└── README.md
```

## Roadmap for meaningful open-source contributions

- [ ] Add authentication and account ownership/authorisation.
- [ ] Add pagination and filtering to ledger history.
- [ ] Add PostgreSQL integration tests and migrations with Alembic.
- [ ] Add structured logs, metrics, and tracing.
- [ ] Add an asynchronous event/outbox pattern; later explore Kafka.
- [ ] Add CI with GitHub Actions.
- [ ] Add rate limiting and stronger abuse protection.
- [ ] Add property-based tests for ledger invariants.

## Contribution

Issues and pull requests are welcome. For changes to financial logic, include tests that
prove the relevant invariants remain true.
