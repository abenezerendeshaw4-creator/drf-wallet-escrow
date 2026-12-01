from django.contrib.auth import get_user_model
from django.db import transaction
from django.shortcuts import get_object_or_404
from rest_framework import generics, status
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView

from accounts.permissions import IsPlatformAdmin
from accounts.serializers import KycUpdateSerializer, RegisterSerializer, UserSerializer
from audit.services import record

User = get_user_model()


class RegisterView(generics.CreateAPIView):
    permission_classes = [AllowAny]
    serializer_class = RegisterSerializer


class MeView(APIView):
    def get(self, request):
        return Response(UserSerializer(request.user).data)


class KycUpdateView(APIView):
    permission_classes = [IsPlatformAdmin]

    @transaction.atomic
    def post(self, request, user_id: int):
        serializer = KycUpdateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        user = get_object_or_404(User.objects.select_for_update(), pk=user_id)
        previous = user.kyc_status
        user.kyc_status = serializer.validated_data["kyc_status"]
        user.save(update_fields=["kyc_status"])
        record(request.user, "kyc.updated", user, {"from": previous, "to": user.kyc_status})
        return Response(UserSerializer(user).data, status=status.HTTP_200_OK)
