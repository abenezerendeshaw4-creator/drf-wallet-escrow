from rest_framework import serializers

from escrow.models import Escrow


class EscrowSerializer(serializers.ModelSerializer):
    class Meta:
        model = Escrow
        fields = [
            "id",
            "buyer",
            "seller",
            "buyer_wallet",
            "amount",
            "currency",
            "description",
            "status",
            "dispute_reason",
            "resolution_note",
            "created_at",
            "updated_at",
        ]
        read_only_fields = fields


class EscrowCreateSerializer(serializers.Serializer):
    seller = serializers.IntegerField()
    wallet = serializers.IntegerField()
    amount = serializers.DecimalField(max_digits=18, decimal_places=2)
    description = serializers.CharField(max_length=255)


class DisputeSerializer(serializers.Serializer):
    reason = serializers.CharField(max_length=2000)


class ResolveSerializer(serializers.Serializer):
    outcome = serializers.ChoiceField(choices=[Escrow.Status.RELEASED, Escrow.Status.REFUNDED])
    note = serializers.CharField(max_length=2000)
