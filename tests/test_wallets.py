from decimal import Decimal

import pytest
from django.db import IntegrityError, transaction

from audit.models import AuditLog
from tests.conftest import client_for, funded_wallet, idem, make_user
from wallets.models import LedgerEntry, Wallet

pytestmark = pytest.mark.django_db


def transfer(client, source, target, amount, **headers):
    return client.post(
        "/api/wallets/transfers/",
        {"from_wallet": source.id, "to_wallet": target.id, "amount": amount},
        format="json",
        **(headers or idem()),
    )


def test_create_and_list_wallets(alice):
    client = client_for(alice)
    assert client.post("/api/wallets/", {"currency": "etb"}, format="json").status_code == 201
    assert client.post("/api/wallets/", {"currency": "ETB"}, format="json").status_code == 400
    assert client.post("/api/wallets/", {"currency": "XYZ"}, format="json").status_code == 400

    wallets = client.get("/api/wallets/").data["results"]
    assert [(w["currency"], w["balance"]) for w in wallets] == [("ETB", "0.00")]


def test_users_cannot_see_other_users_wallets(alice, bob):
    bobs = funded_wallet(bob, "10")
    assert client_for(alice).get(f"/api/wallets/{bobs.id}/").status_code == 404
    assert client_for(alice).get(f"/api/wallets/{bobs.id}/entries/").status_code == 404


def test_only_admins_can_deposit(alice, admin):
    wallet = funded_wallet(alice)
    body = {"amount": "500.00"}
    url = f"/api/wallets/{wallet.id}/deposit/"

    assert client_for(alice).post(url, body, format="json", **idem()).status_code == 403
    res = client_for(admin).post(url, body, format="json", **idem())

    assert res.status_code == 201
    wallet.refresh_from_db()
    assert wallet.balance == Decimal("500.00")


def test_transfer_moves_money_and_writes_both_ledger_sides(alice, bob):
    source, target = funded_wallet(alice, "100"), funded_wallet(bob)

    res = transfer(client_for(alice), source, target, "30.50")

    assert res.status_code == 201
    source.refresh_from_db()
    target.refresh_from_db()
    assert (source.balance, target.balance) == (Decimal("69.50"), Decimal("30.50"))

    entries = LedgerEntry.objects.filter(reference=res.data["reference"])
    assert sorted((e.kind, e.amount) for e in entries) == [
        ("TRANSFER_IN", Decimal("30.50")),
        ("TRANSFER_OUT", Decimal("-30.50")),
    ]
    assert AuditLog.objects.filter(action="wallet.transfer", actor=alice).exists()


@pytest.mark.parametrize(
    ("amount", "status", "code"),
    [("1000", 409, "insufficient_funds"), ("0", 400, "invalid"), ("-5", 400, "invalid")],
)
def test_transfer_rejects_bad_amounts(alice, bob, amount, status, code):
    source, target = funded_wallet(alice, "100"), funded_wallet(bob)
    res = transfer(client_for(alice), source, target, amount)
    assert res.status_code == status
    source.refresh_from_db()
    assert source.balance == Decimal("100.00")


def test_cannot_transfer_from_someone_elses_wallet(alice, bob):
    bobs, alices = funded_wallet(bob, "100"), funded_wallet(alice)
    assert transfer(client_for(alice), bobs, alices, "10").status_code == 403


def test_currency_mismatch_is_rejected(alice, bob):
    source, target = funded_wallet(alice, "100", "ETB"), funded_wallet(bob, "0", "USD")
    res = transfer(client_for(alice), source, target, "10")
    assert res.status_code == 400
    assert res.data["code"] == "currency_mismatch"


def test_unverified_users_cannot_transfer(bob):
    pending = make_user("pending", verified=False)
    source, target = funded_wallet(pending, "100"), funded_wallet(bob)
    assert transfer(client_for(pending), source, target, "10").status_code == 403


def test_idempotency_key_replays_instead_of_transferring_twice(alice, bob):
    source, target = funded_wallet(alice, "100"), funded_wallet(bob)
    client = client_for(alice)
    headers = {"HTTP_IDEMPOTENCY_KEY": "order-77"}

    first = transfer(client, source, target, "40", **headers)
    second = transfer(client, source, target, "40", **headers)

    assert first.status_code == second.status_code == 201
    assert second["Idempotent-Replayed"] == "true"
    assert second.data == first.data
    source.refresh_from_db()
    assert source.balance == Decimal("60.00")


def test_idempotency_key_reused_with_different_body_is_rejected(alice, bob):
    source, target = funded_wallet(alice, "100"), funded_wallet(bob)
    client = client_for(alice)
    headers = {"HTTP_IDEMPOTENCY_KEY": "order-78"}

    transfer(client, source, target, "10", **headers)
    assert transfer(client, source, target, "20", **headers).status_code == 422


def test_failed_request_does_not_burn_the_idempotency_key(alice, bob):
    source, target = funded_wallet(alice, "10"), funded_wallet(bob)
    client = client_for(alice)
    headers = {"HTTP_IDEMPOTENCY_KEY": "retry-me"}

    assert transfer(client, source, target, "10.01", **headers).status_code == 409
    assert transfer(client, source, target, "10.00", **headers).status_code == 201


def test_idempotency_key_header_is_required(alice, bob):
    source, target = funded_wallet(alice, "10"), funded_wallet(bob)
    res = client_for(alice).post(
        "/api/wallets/transfers/",
        {"from_wallet": source.id, "to_wallet": target.id, "amount": "1"},
        format="json",
    )
    assert res.status_code == 400


def test_database_refuses_negative_balances(alice):
    wallet = funded_wallet(alice)
    with pytest.raises(IntegrityError), transaction.atomic():
        Wallet.objects.filter(pk=wallet.pk).update(balance=Decimal("-1"))
