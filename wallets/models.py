import uuid

from django.conf import settings
from django.db import models

from common.money import MoneyField


class Wallet(models.Model):
    owner = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="wallets"
    )
    currency = models.CharField(max_length=3)
    balance = MoneyField(default=0)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["owner", "currency"], name="uniq_wallet_owner_currency"
            ),
            # Last line of defence: the database itself refuses a negative balance.
            models.CheckConstraint(
                condition=models.Q(balance__gte=0), name="wallet_balance_non_negative"
            ),
        ]

    def __str__(self) -> str:
        return f"{self.owner} {self.currency} {self.balance}"


class LedgerEntry(models.Model):
    """Immutable balance change. A wallet's balance always equals the sum of its entries."""

    class Kind(models.TextChoices):
        DEPOSIT = "DEPOSIT"
        TRANSFER_IN = "TRANSFER_IN"
        TRANSFER_OUT = "TRANSFER_OUT"
        ESCROW_HOLD = "ESCROW_HOLD"
        ESCROW_RELEASE = "ESCROW_RELEASE"
        ESCROW_REFUND = "ESCROW_REFUND"

    wallet = models.ForeignKey(Wallet, on_delete=models.PROTECT, related_name="entries")
    kind = models.CharField(max_length=20, choices=Kind.choices)
    amount = MoneyField()  # signed: credits positive, debits negative
    balance_after = MoneyField()
    reference = models.UUIDField(default=uuid.uuid4, db_index=True)
    description = models.CharField(max_length=255, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at", "-id"]
        verbose_name_plural = "ledger entries"
