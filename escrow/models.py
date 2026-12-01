from django.conf import settings
from django.db import models

from common.money import MoneyField


class Escrow(models.Model):
    """
    Funds taken from the buyer's wallet and held until the deal is settled.

        FUNDED ──release (buyer)──► RELEASED      (paid to seller)
          │  └──refund (seller)───► REFUNDED      (returned to buyer)
          └──dispute (either)──► DISPUTED ──resolve (admin)──► RELEASED | REFUNDED
    """

    class Status(models.TextChoices):
        FUNDED = "FUNDED"
        DISPUTED = "DISPUTED"
        RELEASED = "RELEASED"
        REFUNDED = "REFUNDED"

    buyer = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="escrows_as_buyer"
    )
    seller = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="escrows_as_seller"
    )
    buyer_wallet = models.ForeignKey("wallets.Wallet", on_delete=models.PROTECT, related_name="+")
    amount = MoneyField()
    currency = models.CharField(max_length=3)
    description = models.CharField(max_length=255)
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.FUNDED)
    dispute_reason = models.TextField(blank=True)
    resolution_note = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at", "-id"]
        constraints = [
            models.CheckConstraint(condition=models.Q(amount__gt=0), name="escrow_amount_positive"),
            models.CheckConstraint(
                condition=~models.Q(buyer=models.F("seller")), name="escrow_distinct_parties"
            ),
        ]

    @property
    def is_open(self) -> bool:
        return self.status in (self.Status.FUNDED, self.Status.DISPUTED)
