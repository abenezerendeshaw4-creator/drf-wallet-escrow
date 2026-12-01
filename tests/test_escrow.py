from decimal import Decimal

import pytest
from django.db.models import Sum

from audit.models import AuditLog
from escrow.models import Escrow
from tests.conftest import client_for, funded_wallet, idem, make_user
from wallets.models import LedgerEntry, Wallet

pytestmark = pytest.mark.django_db


def open_escrow(buyer, seller, wallet, amount="300.00"):
    res = client_for(buyer).post(
        "/api/escrows/",
        {"seller": seller.id, "wallet": wallet.id, "amount": amount, "description": "Logo design"},
        format="json",
        **idem(),
    )
    assert res.status_code == 201, res.data
    return res.data


def balance(user, currency="ETB") -> Decimal:
    wallet = Wallet.objects.filter(owner=user, currency=currency).first()
    return wallet.balance if wallet else Decimal("0")


def assert_money_conserved(total_deposited: str):
    """Wallets plus open escrows must always equal everything ever deposited."""
    in_wallets = Wallet.objects.aggregate(s=Sum("balance"))["s"] or Decimal(0)
    held = Escrow.objects.filter(status__in=["FUNDED", "DISPUTED"]).aggregate(s=Sum("amount"))[
        "s"
    ] or Decimal(0)
    assert in_wallets + held == Decimal(total_deposited)
    for wallet in Wallet.objects.all():
        ledger = wallet.entries.aggregate(s=Sum("amount"))["s"] or Decimal(0)
        assert ledger == wallet.balance


def test_creating_an_escrow_holds_the_buyers_funds(alice, bob):
    wallet = funded_wallet(alice, "1000")
    escrow = open_escrow(alice, bob, wallet)

    assert escrow["status"] == "FUNDED"
    assert escrow["currency"] == "ETB"
    assert balance(alice) == Decimal("700.00")
    assert LedgerEntry.objects.filter(kind="ESCROW_HOLD", amount=Decimal("-300.00")).exists()
    assert_money_conserved("1000")


def test_buyer_release_pays_seller_creating_their_wallet_if_needed(alice, bob):
    escrow = open_escrow(alice, bob, funded_wallet(alice, "1000"))

    res = client_for(alice).post(f"/api/escrows/{escrow['id']}/release/")

    assert res.status_code == 200
    assert res.data["status"] == "RELEASED"
    assert balance(bob) == Decimal("300.00")
    assert_money_conserved("1000")


def test_only_the_buyer_can_release(alice, bob):
    escrow = open_escrow(alice, bob, funded_wallet(alice, "1000"))
    assert client_for(bob).post(f"/api/escrows/{escrow['id']}/release/").status_code == 403


def test_seller_refund_returns_funds_to_buyer(alice, bob):
    escrow = open_escrow(alice, bob, funded_wallet(alice, "1000"))

    res = client_for(bob).post(f"/api/escrows/{escrow['id']}/refund/")

    assert res.data["status"] == "REFUNDED"
    assert balance(alice) == Decimal("1000.00")
    assert_money_conserved("1000")


def test_settled_escrows_cannot_be_settled_again(alice, bob):
    escrow = open_escrow(alice, bob, funded_wallet(alice, "1000"))
    client_for(alice).post(f"/api/escrows/{escrow['id']}/release/")

    again = client_for(alice).post(f"/api/escrows/{escrow['id']}/release/")
    refund = client_for(bob).post(f"/api/escrows/{escrow['id']}/refund/")

    assert again.status_code == refund.status_code == 409
    assert balance(bob) == Decimal("300.00")


def test_dispute_then_admin_resolves_in_favour_of_the_buyer(alice, bob, admin):
    escrow = open_escrow(alice, bob, funded_wallet(alice, "1000"))
    url = f"/api/escrows/{escrow['id']}"

    disputed = client_for(bob).post(f"{url}/dispute/", {"reason": "Brief changed"}, format="json")
    assert disputed.data["status"] == "DISPUTED"
    # While disputed, neither party can settle on their own.
    assert client_for(alice).post(f"{url}/release/").status_code == 409

    resolve = {"outcome": "REFUNDED", "note": "Work not delivered"}
    assert client_for(alice).post(f"{url}/resolve/", resolve, format="json").status_code == 403
    res = client_for(admin).post(f"{url}/resolve/", resolve, format="json")

    assert res.data["status"] == "REFUNDED"
    assert res.data["resolution_note"] == "Work not delivered"
    assert balance(alice) == Decimal("1000.00")
    assert list(
        AuditLog.objects.filter(object_id=str(escrow["id"])).values_list("action", flat=True)
    ) == ["escrow.resolved_refund", "escrow.disputed", "escrow.created"]
    assert_money_conserved("1000")


def test_escrow_validation(alice, bob):
    wallet = funded_wallet(alice, "100")
    client = client_for(alice)

    def post(**overrides):
        body = {"seller": bob.id, "wallet": wallet.id, "amount": "50", "description": "x"}
        return client.post("/api/escrows/", {**body, **overrides}, format="json", **idem())

    assert post(seller=alice.id).status_code == 400
    assert post(amount="500").status_code == 409
    assert post(wallet=funded_wallet(bob, "100").id).status_code == 403


def test_parties_see_their_escrows_and_outsiders_do_not(alice, bob):
    escrow = open_escrow(alice, bob, funded_wallet(alice, "1000"))
    outsider = make_user("eve")

    assert len(client_for(bob).get("/api/escrows/").data["results"]) == 1
    assert client_for(outsider).get("/api/escrows/").data["results"] == []
    assert client_for(outsider).get(f"/api/escrows/{escrow['id']}/").status_code == 404
