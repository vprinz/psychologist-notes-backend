import uuid

from rest_framework import mixins, status, viewsets
from rest_framework.decorators import action
from rest_framework.response import Response

from audit.mixins import AuditLogMixin
from consents.models import ConsentScope
from consents.permissions import RequiresConsent
from core import storage
from core.viewsets import TenantViewSetMixin
from transcripts.tasks import transcribe_session

from .models import AudioArtifact, AudioArtifactStatus, Session, SessionStatus
from .serializers import (
    RecordingFinalizeSerializer,
    RecordingPartsSerializer,
    SessionSerializer,
)


class SessionViewSet(
    AuditLogMixin,
    TenantViewSetMixin,
    mixins.CreateModelMixin,
    mixins.ListModelMixin,
    mixins.RetrieveModelMixin,
    viewsets.GenericViewSet,
):
    """Оболочка сессий (Фаза 1): создание и история. Статусы двигают
    upload/finalize и worker (Фазы 2-4), а не клиент через API."""

    queryset = Session.objects.all()
    serializer_class = SessionSerializer
    audit_entity = "session"

    # Запись и запуск AI-пайплайна закрыты гейтом согласия (CLAUDE.md).
    # Finalize требует все scope: дальше пайплайн автоматический
    # (транскрибация → хранение → генерация), спросить позже негде.
    CONSENT_GATES = {
        "recording_start": [ConsentScope.RECORDING],
        "recording_parts": [ConsentScope.RECORDING],
        "recording_finalize": list(ConsentScope.values),
    }

    def get_permissions(self):
        permissions = super().get_permissions()
        for scope in self.CONSENT_GATES.get(self.action, []):
            permissions.append(RequiresConsent(scope))
        return permissions

    def get_queryset(self):
        queryset = super().get_queryset()
        client_id = self.request.query_params.get("client")
        if client_id is not None:
            queryset = queryset.filter(client_id=client_id)
        return queryset

    @action(detail=True, methods=["post"], url_path="recording/start")
    def recording_start(self, request, pk=None):
        session = self.get_object()
        if session.status != SessionStatus.RECORDING:
            return Response(
                {"detail": "Сессия не в статусе записи."},
                status=status.HTTP_409_CONFLICT,
            )
        artifact = getattr(session, "audio_artifact", None)
        if artifact is None:
            object_key = f"sessions/{session.id}/{uuid.uuid4().hex}.webm"
            artifact = AudioArtifact.objects.create(
                therapist=session.therapist,
                session=session,
                object_key=object_key,
                multipart_id=storage.create_multipart_upload(object_key),
            )
        # Идемпотентность — recovery после перезагрузки продолжает тот же upload
        return Response({"status": artifact.status})

    @action(detail=True, methods=["post"], url_path="recording/parts")
    def recording_parts(self, request, pk=None):
        session = self.get_object()
        artifact = self._uploading_artifact(session)
        if artifact is None:
            return Response(
                {"detail": "Загрузка не начата или уже завершена."},
                status=status.HTTP_409_CONFLICT,
            )
        serializer = RecordingPartsSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        urls = {
            str(n): storage.presign_upload_part(
                artifact.object_key, artifact.multipart_id, n
            )
            for n in serializer.validated_data["part_numbers"]
        }
        return Response({"urls": urls})

    @action(detail=True, methods=["post"], url_path="recording/finalize")
    def recording_finalize(self, request, pk=None):
        session = self.get_object()
        artifact = self._uploading_artifact(session)
        if artifact is None:
            return Response(
                {"detail": "Загрузка не начата или уже завершена."},
                status=status.HTTP_409_CONFLICT,
            )
        serializer = RecordingFinalizeSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        expected = serializer.validated_data["parts_count"]

        parts = storage.list_parts(artifact.object_key, artifact.multipart_id)
        uploaded_numbers = sorted(p["PartNumber"] for p in parts)
        if uploaded_numbers != list(range(1, expected + 1)):
            missing = sorted(set(range(1, expected + 1)) - set(uploaded_numbers))
            return Response(
                {"detail": "Загружены не все части.", "missing_parts": missing},
                status=status.HTTP_400_BAD_REQUEST,
            )

        storage.complete_multipart_upload(
            artifact.object_key,
            artifact.multipart_id,
            sorted(parts, key=lambda p: p["PartNumber"]),
        )
        artifact.status = AudioArtifactStatus.COMPLETED
        artifact.save(update_fields=["status"])
        session.transition_to(SessionStatus.UPLOADING)
        transcribe_session.defer(session_id=session.id)
        return Response(SessionSerializer(session).data)

    def _uploading_artifact(self, session):
        artifact = getattr(session, "audio_artifact", None)
        if artifact is None or artifact.status != AudioArtifactStatus.UPLOADING:
            return None
        return artifact
