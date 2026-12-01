"""
Real concurrency against PostgreSQL: each thread gets its own DB connection, so these
exercise SELECT ... FOR UPDATE and the unique index used for idempotency.
"""

from concurrent.futures import ThreadPoolExecutor
from decimal import Decimal

import pytest
from django.db import connection

from tests.conftest import client_for, funded_wallet, make_user
from wallets.models import Wallet

pytestmark = pytest.mark.django_db(transaction=True)


def run_in_threads(fn, count: int):
    def wrapped(i):
        try:
            return fn(i)
        finally:
            connection.close()

    with ThreadPoolExecutor(max_workers=count) as pool:
        return list(pool.map(wrapped, range(count)))


def test_concurrent_transfers_never_overdraw():
    alice, bob = make_user("alice"), make_user("bob")
    source, target = funded_wallet(alice, "50"), funded_wallet(bob)

    def attempt(i):
        return (
            client_for(alice)
            .post(
                "/api/wallets/transfers/",
                {"from_wallet": source.id, "to_wallet": target.id, "amount": "10"},
                format="json",
                HTTP_IDEMPOTENCY_KEY=f"k-{i}",
            )
            .status_code
        )

    statuses = run_in_threads(attempt, 12)

    assert statuses.count(201) == 5
    assert statuses.count(409) == 7
    source.refresh_from_db()
    target.refresh_from_db()
    assert (source.balance, target.balance) == (Decimal("0.00"), Decimal("50.00"))


def test_opposite_transfers_do_not_deadlock():
    alice, bob = make_user("alice"), make_user("bob")
    a, b = funded_wallet(alice, "100"), funded_wallet(bob, "100")

    def attempt(i):
        user, src, dst = (alice, a, b) if i % 2 == 0 else (bob, b, a)
        return (
            client_for(user)
            .post(
                "/api/wallets/transfers/",
                {"from_wallet": src.id, "to_wallet": dst.id, "amount": "1"},
                format="json",
                HTTP_IDEMPOTENCY_KEY=f"x-{i}",
            )
            .status_code
        )

    assert run_in_threads(attempt, 20) == [201] * 20
    total = sum(w.balance for w in Wallet.objects.all())
    assert total == Decimal("200.00")


def test_same_idempotency_key_in_parallel_moves_money_once():
    alice, bob = make_user("alice"), make_user("bob")
    source, target = funded_wallet(alice, "100"), funded_wallet(bob)

    def attempt(_):
        res = client_for(alice).post(
            "/api/wallets/transfers/",
            {"from_wallet": source.id, "to_wallet": target.id, "amount": "25"},
            format="json",
            HTTP_IDEMPOTENCY_KEY="same-key",
        )
        return res.status_code, res.data["reference"]

    results = run_in_threads(attempt, 8)

    assert {status for status, _ in results} == {201}
    assert len({ref for _, ref in results}) == 1
    source.refresh_from_db()
    assert source.balance == Decimal("75.00")
