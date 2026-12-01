from django.conf import settings
from rest_framework import serializers

from wallets.models import LedgerEntry, Wallet

AMOUNT = dict(max_digits=18, decimal_places=2)


class WalletSerializer(serializers.ModelSerializer):
    class Meta:
        model = Wallet
        fields = ["id", "currency", "balance", "created_at"]
        read_only_fields = ["id", "balance", "created_at"]

    def validate_currency(self, value: str) -> str:
        value = value.upper()
        if value not in settings.SUPPORTED_CURRENCIES:
            raise serializers.ValidationError(
                f"Supported: {', '.join(settings.SUPPORTED_CURRENCIES)}"
            )
        return value


class LedgerEntrySerializer(serializers.ModelSerializer):
    class Meta:
        model = LedgerEntry
        fields = ["id", "kind", "amount", "balance_after", "reference", "description", "created_at"]


class DepositSerializer(serializers.Serializer):
    amount = serializers.DecimalField(**AMOUNT)
    description = serializers.CharField(max_length=255, required=False, default="")


class TransferSerializer(serializers.Serializer):
    from_wallet = serializers.IntegerField()
    to_wallet = serializers.IntegerField()
    amount = serializers.DecimalField(**AMOUNT)
    description = serializers.CharField(max_length=255, required=False, default="")
