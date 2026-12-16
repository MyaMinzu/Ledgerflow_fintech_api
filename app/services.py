from decimal import Decimal
from sqlalchemy import select, func
from sqlalchemy.orm import Session
from .models import Account, LedgerEntry, Transfer


class DomainError(Exception):
    def __init__(self, message: str, status_code: int = 400):
        self.message = message
        self.status_code = status_code
        super().__init__(message)


def get_balance(db: Session, account_id: int) -> Decimal:
    total = db.scalar(
        select(func.coalesce(func.sum(LedgerEntry.amount), 0))
        .where(LedgerEntry.account_id == account_id)
    )
    return Decimal(total)


def create_account(db: Session, owner_name: str, currency: str) -> Account:
    account = Account(owner_name=owner_name.strip(), currency=currency)
    db.add(account)
    db.commit()
    db.refresh(account)
    return account


def post_deposit(db: Session, account_id: int, amount: Decimal, description: str) -> LedgerEntry:
    if amount <= 0:
        raise DomainError("Amount must be greater than zero")
    account = db.get(Account, account_id)
    if account is None:
        raise DomainError("Account not found", 404)
    entry = LedgerEntry(
        account_id=account_id,
        amount=amount,
        currency=account.currency,
        entry_type="CREDIT",
        description=description or "Demo funding",
    )
    db.add(entry)
    db.commit()
    db.refresh(entry)
    return entry


def create_transfer(
    db: Session,
    from_account_id: int,
    to_account_id: int,
    amount: Decimal,
    description: str,
    idempotency_key: str,
) -> tuple[Transfer, bool]:
    if amount <= 0:
        raise DomainError("Amount must be greater than zero")
    if from_account_id == to_account_id:
        raise DomainError("Source and destination accounts must be different")

    existing = db.scalar(
        select(Transfer).where(Transfer.idempotency_key == idempotency_key)
    )
    if existing:
        return existing, True

    source = db.get(Account, from_account_id)
    target = db.get(Account, to_account_id)
    if source is None or target is None:
        raise DomainError("Source or destination account not found", 404)
    if source.currency != target.currency:
        raise DomainError("Cross-currency transfers are not supported")
    if get_balance(db, source.id) < amount:
        raise DomainError("Insufficient funds")

    try:
        transfer = Transfer(
            from_account_id=source.id,
            to_account_id=target.id,
            amount=amount,
            currency=source.currency,
            description=description,
            idempotency_key=idempotency_key,
        )
        db.add(transfer)
        db.flush()

        db.add_all([
            LedgerEntry(
                account_id=source.id, transfer_id=transfer.id, amount=-amount,
                currency=source.currency, entry_type="DEBIT", description=description
            ),
            LedgerEntry(
                account_id=target.id, transfer_id=transfer.id, amount=amount,
                currency=target.currency, entry_type="CREDIT", description=description
            ),
        ])
        db.commit()
        db.refresh(transfer)
        return transfer, False
    except Exception:
        db.rollback()
        # A concurrent request may have won the idempotency-key race.
        existing = db.scalar(
            select(Transfer).where(Transfer.idempotency_key == idempotency_key)
        )
        if existing:
            return existing, True
        raise
