from rest_framework import mixins, viewsets

from audit.mixins import AuditLogMixin
from core.viewsets import TenantViewSetMixin

from .models import Generation, GenerationStatus
from .serializers import GenerationSerializer


class GenerationViewSet(
    AuditLogMixin,
    TenantViewSetMixin,
    mixins.ListModelMixin,
    mixins.RetrieveModelMixin,
    mixins.UpdateModelMixin,
    viewsets.GenericViewSet,
):
    """Черновики создаёт только worker; специалист их читает и правит
    (edited_text). ai_draft неизменяем — правка хранится отдельно."""

    queryset = Generation.objects.all()
    serializer_class = GenerationSerializer
    audit_entity = "generation"

    def get_queryset(self):
        queryset = super().get_queryset()
        session_id = self.request.query_params.get("session")
        if session_id is not None:
            queryset = queryset.filter(session_id=session_id)
        return queryset

    def perform_update(self, serializer):
        serializer.save(status=GenerationStatus.EDITED)
