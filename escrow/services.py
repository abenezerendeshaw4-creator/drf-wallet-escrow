import uuid
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.db import transaction
from rest_framework.exceptions import PermissionDenied, ValidationError

from audit.services import record
from common.exceptions import InvalidTransition
from common.money import quantize
from escrow.models import Escrow
from wallets.models import LedgerEntry, Wallet
from wallets.services import apply_entry, lock_wallets

User = get_user_model()
Status = Escrow.Status


def _lock_escrow(escrow_id: int) -> Escrow:
    try:
        return Escrow.objects.select_for_update().get(pk=escrow_id)
    except Escrow.DoesNotExist as exc:
        raise ValidationError({"escrow": "Not found."}) from exc


def _require_status(escrow: Escrow, *allowed: str) -> None:
    if escrow.status not in allowed:
        raise InvalidTransition(f"Escrow is {escrow.status}; expected {' or '.join(allowed)}.")


@transaction.atomic
def create_escrow(
    buyer, seller_id: int, wallet_id: int, amount: Decimal, description: str
) -> Escrow:
    amount = quantize(amount)
    if amount <= 0:
        raise ValidationError({"amount": "Must be greater than zero."})
    if seller_id == buyer.id:
        raise ValidationError({"seller": "You cannot open an escrow with yourself."})
    seller = User.objects.filter(pk=seller_id, is_active=True).first()
    if seller is None:
        raise ValidationError({"seller": "Unknown seller."})

    wallet = lock_wallets(wallet_id)[wallet_id]
    if wallet.owner_id != buyer.id:
        raise PermissionDenied("You can only fund an escrow from your own wallet.")

    escrow = Escrow.objects.create(
        buyer=buyer,
        seller=seller,
        buyer_wallet=wallet,
        amount=amount,
        currency=wallet.currency,
        description=description,
    )
    apply_entry(wallet, -amount, LedgerEntry.Kind.ESCROW_HOLD, _ref(escrow), description)
    record(buyer, "escrow.created", escrow, {"amount": amount, "seller": seller.id})
    return escrow


@transaction.atomic
def release(actor, escrow_id: int) -> Escrow:
    escrow = _lock_escrow(escrow_id)
    if actor.id != escrow.buyer_id:
        raise PermissionDenied("Only the buyer can release funds.")
    _require_status(escrow, Status.FUNDED)
    return _pay_seller(actor, escrow, "escrow.released")


@transaction.atomic
def refund(actor, escrow_id: int) -> Escrow:
    escrow = _lock_escrow(escrow_id)
    if actor.id != escrow.seller_id:
        raise PermissionDenied("Only the seller can refund the buyer.")
    _require_status(escrow, Status.FUNDED)
    return _refund_buyer(actor, escrow, "escrow.refunded")


@transaction.atomic
def dispute(actor, escrow_id: int, reason: str) -> Escrow:
    escrow = _lock_escrow(escrow_id)
    if actor.id not in (escrow.buyer_id, escrow.seller_id):
        raise PermissionDenied("Only a party to the escrow can dispute it.")
    _require_status(escrow, Status.FUNDED)
    escrow.status = Status.DISPUTED
    escrow.dispute_reason = reason
    escrow.save(update_fields=["status", "dispute_reason", "updated_at"])
    record(actor, "escrow.disputed", escrow, {"reason": reason})
    return escrow


@transaction.atomic
def resolve(actor, escrow_id: int, outcome: str, note: str) -> Escrow:
    """Admin decision on a disputed escrow: pay the seller or refund the buyer."""
    if not actor.is_platform_admin:
        raise PermissionDenied("Only admins can resolve disputes.")
    escrow = _lock_escrow(escrow_id)
    _require_status(escrow, Status.DISPUTED)
    escrow.resolution_note = note
    if outcome == Status.RELEASED:
        return _pay_seller(actor, escrow, "escrow.resolved_release")
    if outcome == Status.REFUNDED:
        return _refund_buyer(actor, escrow, "escrow.resolved_refund")
    raise ValidationError({"outcome": "Must be RELEASED or REFUNDED."})


def _pay_seller(actor, escrow: Escrow, action: str) -> Escrow:
    seller_wallet, _ = Wallet.objects.get_or_create(owner=escrow.seller, currency=escrow.currency)
    wallet = lock_wallets(seller_wallet.id)[seller_wallet.id]
    apply_entry(
        wallet, escrow.amount, LedgerEntry.Kind.ESCROW_RELEASE, _ref(escrow), escrow.description
    )
    return _close(actor, escrow, Status.RELEASED, action)


def _refund_buyer(actor, escrow: Escrow, action: str) -> Escrow:
    wallet = lock_wallets(escrow.buyer_wallet_id)[escrow.buyer_wallet_id]
    apply_entry(
        wallet, escrow.amount, LedgerEntry.Kind.ESCROW_REFUND, _ref(escrow), escrow.description
    )
    return _close(actor, escrow, Status.REFUNDED, action)


def _close(actor, escrow: Escrow, status: str, action: str) -> Escrow:
    escrow.status = status
    escrow.save(update_fields=["status", "resolution_note", "updated_at"])
    record(actor, action, escrow, {"amount": escrow.amount})
    return escrow


def _ref(escrow: Escrow) -> uuid.UUID:
    """Deterministic ledger reference so all entries for one escrow can be found together."""
    return uuid.uuid5(uuid.NAMESPACE_URL, f"escrow:{escrow.pk}")
