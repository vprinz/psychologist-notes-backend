from django.db import models

from core.fields import EncryptedTextField
from core.models import TenantModel
from therapy_sessions.models import Session


class Transcript(TenantModel):
    """Хранится по умолчанию + ручное удаление + авто-TTL (Architecture §3)."""

    session = models.OneToOneField(
        Session, on_delete=models.CASCADE, related_name="transcript"
    )
    text = EncryptedTextField()
    created_at = models.DateTimeField(auto_now_add=True)
    delete_after = models.DateTimeField(null=True, blank=True)
    deleted_at = models.DateTimeField(null=True, blank=True)

    def __str__(self):
        return f"Транскрипт сессии {self.session_id}"
