from rest_framework.generics import RetrieveAPIView, get_object_or_404

from .models import Transcript
from .serializers import TranscriptSerializer


class SessionTranscriptView(RetrieveAPIView):
    serializer_class = TranscriptSerializer

    def get_object(self):
        return get_object_or_404(
            Transcript.objects.filter(
                therapist=self.request.user, deleted_at__isnull=True
            ),
            session_id=self.kwargs["session_id"],
        )
