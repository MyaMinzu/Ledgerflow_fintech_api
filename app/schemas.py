from datetime import datetime
from decimal import Decimal
from pydantic import BaseModel, ConfigDict, Field, field_validator


class AccountCreate(BaseModel):
    owner_name: str = Field(min_length=1, max_length=120)
    currency: str = Field(default="GBP", min_length=3, max_length=3)

    @field_validator("currency")
    @classmethod
    def uppercase_currency(cls, value: str) -> str:
        value = value.upper()
        if not value.isalpha():
            raise ValueError("Currency must contain three letters")
        return value


class AccountRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    owner_name: str
    currency: str
    balance: Decimal
    created_at: datetime


class MoneyMovement(BaseModel):
    amount: Decimal = Field(gt=0, max_digits=18, decimal_places=2)
    description: str = Field(default="", max_length=255)


class TransferCreate(MoneyMovement):
    from_account_id: int = Field(gt=0)
    to_account_id: int = Field(gt=0)


class TransferRead(BaseModel):
    id: int
    from_account_id: int
    to_account_id: int
    amount: Decimal
    currency: str
    description: str
    idempotency_key: str
    created_at: datetime


class LedgerEntryRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    account_id: int
    transfer_id: int | None
    amount: Decimal
    currency: str
    entry_type: str
    description: str
    created_at: datetime
