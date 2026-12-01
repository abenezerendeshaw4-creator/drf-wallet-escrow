from rest_framework import generics, serializers

from accounts.permissions import IsPlatformAdmin
from audit.models import AuditLog


class AuditLogSerializer(serializers.ModelSerializer):
    actor = serializers.StringRelatedField()

    class Meta:
        model = AuditLog
        fields = ["id", "actor", "action", "object_type", "object_id", "data", "created_at"]


class AuditLogListView(generics.ListAPIView):
    permission_classes = [IsPlatformAdmin]
    serializer_class = AuditLogSerializer

    def get_queryset(self):
        qs = AuditLog.objects.select_related("actor")
        params = self.request.query_params
        for field in ("action", "object_type", "object_id"):
            if params.get(field):
                qs = qs.filter(**{field: params[field]})
        return qs
