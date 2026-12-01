import uuid
from decimal import Decimal

from django.db import transaction
from rest_framework.exceptions import PermissionDenied, ValidationError

from audit.services import record
from common.exceptions import CurrencyMismatch, InsufficientFunds
from common.money import quantize
from wallets.models import LedgerEntry, Wallet


def lock_wallets(*wallet_ids: int) -> dict[int, Wallet]:
    """
    SELECT ... FOR UPDATE in ascending id order. Locking in a consistent order means two
    opposite transfers (A→B and B→A) can't deadlock each other.
    """
    wallets = Wallet.objects.select_for_update().filter(id__in=wallet_ids).order_by("id")
    by_id = {w.id: w for w in wallets}
    missing = set(wallet_ids) - by_id.keys()
    if missing:
        raise ValidationError({"wallet": f"Unknown wallet(s): {sorted(missing)}"})
    return by_id


def apply_entry(
    wallet: Wallet, amount: Decimal, kind: str, reference: uuid.UUID, description: str = ""
) -> LedgerEntry:
    """Changes a locked wallet's balance and writes the matching ledger entry."""
    new_balance = wallet.balance + amount
    if new_balance < 0:
        raise InsufficientFunds()
    wallet.balance = new_balance
    wallet.save(update_fields=["balance"])
    return LedgerEntry.objects.create(
        wallet=wallet,
        kind=kind,
        amount=amount,
        balance_after=new_balance,
        reference=reference,
        description=description,
    )


def _positive(amount: Decimal) -> Decimal:
    amount = quantize(amount)
    if amount <= 0:
        raise ValidationError({"amount": "Must be greater than zero."})
    return amount


@transaction.atomic
def deposit(actor, wallet_id: int, amount: Decimal, description: str = "") -> LedgerEntry:
    amount = _positive(amount)
    wallet = lock_wallets(wallet_id)[wallet_id]
    entry = apply_entry(wallet, amount, LedgerEntry.Kind.DEPOSIT, uuid.uuid4(), description)
    record(actor, "wallet.deposit", wallet, {"amount": amount, "reference": entry.reference})
    return entry


@transaction.atomic
def transfer(
    actor, from_wallet_id: int, to_wallet_id: int, amount: Decimal, description: str = ""
) -> uuid.UUID:
    amount = _positive(amount)
    if from_wallet_id == to_wallet_id:
        raise ValidationError({"to_wallet": "Cannot transfer to the same wallet."})

    wallets = lock_wallets(from_wallet_id, to_wallet_id)
    source, target = wallets[from_wallet_id], wallets[to_wallet_id]
    if source.owner_id != actor.id:
        raise PermissionDenied("You can only transfer from your own wallet.")
    if source.currency != target.currency:
        raise CurrencyMismatch()

    reference = uuid.uuid4()
    apply_entry(source, -amount, LedgerEntry.Kind.TRANSFER_OUT, reference, description)
    apply_entry(target, amount, LedgerEntry.Kind.TRANSFER_IN, reference, description)
    record(
        actor,
        "wallet.transfer",
        source,
        {"to_wallet": target.id, "amount": amount, "reference": reference},
    )
    return reference
