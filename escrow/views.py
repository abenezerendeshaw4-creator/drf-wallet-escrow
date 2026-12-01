from django.db.models import Q
from rest_framework import generics, status
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from accounts.permissions import IsKycVerified, IsPlatformAdmin
from common.idempotency import idempotent
from escrow import services
from escrow.models import Escrow
from escrow.serializers import (
    DisputeSerializer,
    EscrowCreateSerializer,
    EscrowSerializer,
    ResolveSerializer,
)


def _visible_escrows(user):
    if user.is_platform_admin:
        return Escrow.objects.all()
    return Escrow.objects.filter(Q(buyer=user) | Q(seller=user))


class EscrowListCreateView(generics.ListAPIView):
    serializer_class = EscrowSerializer

    def get_queryset(self):
        qs = _visible_escrows(self.request.user)
        if status_filter := self.request.query_params.get("status"):
            qs = qs.filter(status=status_filter.upper())
        return qs

    def get_permissions(self):
        if self.request.method == "POST":
            return [IsAuthenticated(), IsKycVerified()]
        return super().get_permissions()

    @idempotent
    def post(self, request):
        serializer = EscrowCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        escrow = services.create_escrow(
            request.user, data["seller"], data["wallet"], data["amount"], data["description"]
        )
        return Response(EscrowSerializer(escrow).data, status=status.HTTP_201_CREATED)


class EscrowDetailView(generics.RetrieveAPIView):
    serializer_class = EscrowSerializer

    def get_queryset(self):
        return _visible_escrows(self.request.user)


class _EscrowAction(APIView):
    """Base for state-changing actions. Ownership/role rules live in the service layer."""

    def respond(self, escrow: Escrow) -> Response:
        return Response(EscrowSerializer(escrow).data)


class ReleaseView(_EscrowAction):
    def post(self, request, pk: int):
        return self.respond(services.release(request.user, pk))


class RefundView(_EscrowAction):
    def post(self, request, pk: int):
        return self.respond(services.refund(request.user, pk))


class DisputeView(_EscrowAction):
    def post(self, request, pk: int):
        serializer = DisputeSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        return self.respond(services.dispute(request.user, pk, serializer.validated_data["reason"]))


class ResolveView(_EscrowAction):
    permission_classes = [IsPlatformAdmin]

    def post(self, request, pk: int):
        serializer = ResolveSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        return self.respond(services.resolve(request.user, pk, data["outcome"], data["note"]))
