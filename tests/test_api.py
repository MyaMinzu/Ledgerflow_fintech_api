from decimal import Decimal


def create_account(client, owner):
    response = client.post("/accounts", json={"owner_name": owner, "currency": "GBP"})
    assert response.status_code == 201
    return response.json()["id"]


def test_health_check(client):
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json()["status"] == "ok"


def test_create_account_starts_with_zero_balance(client):
    account_id = create_account(client, "Mya")
    response = client.get(f"/accounts/{account_id}")
    assert response.status_code == 200
    assert Decimal(response.json()["balance"]) == Decimal("0.00")


def test_transfer_moves_money_and_creates_two_ledger_entries(client):
    source = create_account(client, "Aye")
    target = create_account(client, "Mya")

    deposit = client.post(
        f"/accounts/{source}/deposit",
        json={"amount": "100.00", "description": "Test funding"},
    )
    assert deposit.status_code == 201

    transfer = client.post(
        "/transfers",
        headers={"Idempotency-Key": "test-transfer-0001"},
        json={
            "from_account_id": source,
            "to_account_id": target,
            "amount": "35.50",
            "description": "Lunch",
        },
    )
    assert transfer.status_code == 200

    source_balance = client.get(f"/accounts/{source}").json()["balance"]
    target_balance = client.get(f"/accounts/{target}").json()["balance"]
    assert Decimal(source_balance) == Decimal("64.50")
    assert Decimal(target_balance) == Decimal("35.50")

    source_entries = client.get(f"/accounts/{source}/transactions").json()
    target_entries = client.get(f"/accounts/{target}/transactions").json()
    assert len(source_entries) == 2
    assert len(target_entries) == 1
    assert Decimal(source_entries[0]["amount"]) + Decimal(target_entries[0]["amount"]) == 0


def test_insufficient_funds_are_rejected(client):
    source = create_account(client, "Aye")
    target = create_account(client, "Mya")
    response = client.post(
        "/transfers",
        headers={"Idempotency-Key": "test-transfer-0002"},
        json={
            "from_account_id": source,
            "to_account_id": target,
            "amount": "10.00",
            "description": "Should fail",
        },
    )
    assert response.status_code == 400
    assert response.json()["detail"] == "Insufficient funds"


def test_idempotency_key_prevents_duplicate_transfer(client):
    source = create_account(client, "Aye")
    target = create_account(client, "Mya")
    client.post(
        f"/accounts/{source}/deposit",
        json={"amount": "50.00", "description": "Funding"},
    )
    payload = {
        "from_account_id": source,
        "to_account_id": target,
        "amount": "10.00",
        "description": "Repeated request",
    }
    headers = {"Idempotency-Key": "same-request-key-001"}

    first = client.post("/transfers", headers=headers, json=payload)
    second = client.post("/transfers", headers=headers, json=payload)

    assert first.status_code == 200
    assert second.status_code == 200
    assert first.json()["id"] == second.json()["id"]
    assert Decimal(client.get(f"/accounts/{source}").json()["balance"]) == Decimal("40.00")


def test_cross_currency_transfer_is_rejected(client):
    source = create_account(client, "Aye")
    target_response = client.post(
        "/accounts", json={"owner_name": "Mya", "currency": "USD"}
    )
    target = target_response.json()["id"]
    client.post(
        f"/accounts/{source}/deposit",
        json={"amount": "20.00", "description": "Funding"},
    )
    response = client.post(
        "/transfers",
        headers={"Idempotency-Key": "currency-test-001"},
        json={
            "from_account_id": source,
            "to_account_id": target,
            "amount": "5.00",
            "description": "Invalid FX",
        },
    )
    assert response.status_code == 400
    assert response.json()["detail"] == "Cross-currency transfers are not supported"
