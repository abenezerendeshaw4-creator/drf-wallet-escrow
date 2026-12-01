from django.db import IntegrityError, transaction
from django.shortcuts import get_object_or_404
from rest_framework import generics, status
from rest_framework.exceptions import ValidationError
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from accounts.permissions import IsKycVerified, IsPlatformAdmin
from common.idempotency import idempotent
from wallets import services
from wallets.models import Wallet
from wallets.serializers import (
    DepositSerializer,
    LedgerEntrySerializer,
    TransferSerializer,
    WalletSerializer,
)


class WalletListCreateView(generics.ListCreateAPIView):
    serializer_class = WalletSerializer

    def get_queryset(self):
        return Wallet.objects.filter(owner=self.request.user).order_by("currency")

    def perform_create(self, serializer):
        try:
            with transaction.atomic():
                serializer.save(owner=self.request.user)
        except IntegrityError as exc:
            raise ValidationError(
                {"currency": "You already have a wallet in this currency."}
            ) from exc


class WalletDetailView(generics.RetrieveAPIView):
    serializer_class = WalletSerializer

    def get_queryset(self):
        return Wallet.objects.filter(owner=self.request.user)


class LedgerEntryListView(generics.ListAPIView):
    serializer_class = LedgerEntrySerializer

    def get_queryset(self):
        wallet = get_object_or_404(Wallet, pk=self.kwargs["pk"], owner=self.request.user)
        return wallet.entries.all()


class DepositView(APIView):
    """Credits a wallet. Admin-only: stands in for a confirmed payment-provider callback."""

    permission_classes = [IsPlatformAdmin]

    @idempotent
    def post(self, request, pk: int):
        serializer = DepositSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        entry = services.deposit(request.user, pk, **serializer.validated_data)
        return Response(LedgerEntrySerializer(entry).data, status=status.HTTP_201_CREATED)


class TransferView(APIView):
    permission_classes = [IsAuthenticated, IsKycVerified]

    @idempotent
    def post(self, request):
        serializer = TransferSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        reference = services.transfer(
            request.user,
            data["from_wallet"],
            data["to_wallet"],
            data["amount"],
            data["description"],
        )
        return Response({"reference": str(reference)}, status=status.HTTP_201_CREATED)
