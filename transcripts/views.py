from django.utils import timezone
from rest_framework.generics import RetrieveDestroyAPIView, get_object_or_404

from audit.mixins import AuditLogMixin

from .models import Transcript
from .serializers import TranscriptSerializer


class SessionTranscriptView(AuditLogMixin, RetrieveDestroyAPIView):
    serializer_class = TranscriptSerializer
    audit_entity = "transcript"

    def get_object(self):
        return get_object_or_404(
            Transcript.objects.filter(
                therapist=self.request.user, deleted_at__isnull=True
            ),
            session_id=self.kwargs["session_id"],
        )

    def perform_destroy(self, transcript):
        # Ручное удаление (Architecture §3): текст стирается, строка остаётся
        # как след, что транскрипт существовал и был удалён
        transcript.text = ""
        transcript.deleted_at = timezone.now()
        transcript.save(update_fields=["text", "deleted_at"])

    def _audit_entity_id(self):
        return self.kwargs.get("session_id")
