from contextlib import asynccontextmanager
from decimal import Decimal
from fastapi import Depends, FastAPI, Header, HTTPException, Response, status
from sqlalchemy import select
from sqlalchemy.orm import Session
from .database import Base, engine, get_db
from .models import Account, LedgerEntry
from .schemas import (
    AccountCreate, AccountRead, LedgerEntryRead, MoneyMovement,
    TransferCreate, TransferRead,
)
from .services import (
    DomainError, create_account, create_transfer, get_balance, post_deposit,
)


@asynccontextmanager
async def lifespan(app: FastAPI):
    Base.metadata.create_all(bind=engine)
    yield


app = FastAPI(
    title="LedgerFlow API",
    description="Educational fintech ledger API demonstrating double-entry transfers.",
    version="1.0.0",
    lifespan=lifespan,
)


@app.exception_handler(DomainError)
async def domain_error_handler(request, exc: DomainError):
    return Response(
        content=f'{{"detail":"{exc.message}"}}',
        status_code=exc.status_code,
        media_type="application/json",
    )


@app.get("/health", tags=["system"])
def health():
    return {"status": "ok", "service": "ledgerflow-api"}


@app.post("/accounts", response_model=AccountRead, status_code=status.HTTP_201_CREATED, tags=["accounts"])
def create_account_endpoint(payload: AccountCreate, db: Session = Depends(get_db)):
    account = create_account(db, payload.owner_name, payload.currency)
    return AccountRead(
        id=account.id, owner_name=account.owner_name, currency=account.currency,
        balance=Decimal("0.00"), created_at=account.created_at
    )


@app.get("/accounts/{account_id}", response_model=AccountRead, tags=["accounts"])
def get_account(account_id: int, db: Session = Depends(get_db)):
    account = db.get(Account, account_id)
    if account is None:
        raise HTTPException(status_code=404, detail="Account not found")
    return AccountRead(
        id=account.id, owner_name=account.owner_name, currency=account.currency,
        balance=get_balance(db, account.id), created_at=account.created_at
    )


@app.post("/accounts/{account_id}/deposit", response_model=LedgerEntryRead, status_code=201, tags=["ledger"])
def deposit(account_id: int, payload: MoneyMovement, db: Session = Depends(get_db)):
    try:
        return post_deposit(db, account_id, payload.amount, payload.description)
    except DomainError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.message)


@app.post("/transfers", response_model=TransferRead, tags=["transfers"])
def transfer(
    payload: TransferCreate,
    response: Response,
    idempotency_key: str = Header(alias="Idempotency-Key", min_length=8, max_length=128),
    db: Session = Depends(get_db),
):
    try:
        result, replayed = create_transfer(
            db, payload.from_account_id, payload.to_account_id,
            payload.amount, payload.description, idempotency_key
        )
        if replayed:
            response.headers["Idempotency-Replayed"] = "true"
        return result
    except DomainError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.message)


@app.get("/accounts/{account_id}/transactions", response_model=list[LedgerEntryRead], tags=["ledger"])
def account_transactions(account_id: int, db: Session = Depends(get_db)):
    if db.get(Account, account_id) is None:
        raise HTTPException(status_code=404, detail="Account not found")
    return list(db.scalars(
        select(LedgerEntry)
        .where(LedgerEntry.account_id == account_id)
        .order_by(LedgerEntry.created_at.desc(), LedgerEntry.id.desc())
    ))
