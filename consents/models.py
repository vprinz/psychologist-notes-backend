import uuid

from django.db import models
from django.utils import timezone

from clients.models import Client
from core.models import TenantModel


class ConsentScope(models.TextChoices):
    RECORDING = "recording", "Запись сессии"
    AI_PROCESSING = "ai_processing", "Обработка AI"
    TRANSCRIPT_STORAGE = "transcript_storage", "Хранение транскрипта"


class ConsentQuerySet(models.QuerySet):
    def active(self):
        return self.filter(signed_at__isnull=False, revoked_at__isnull=True)


class Consent(TenantModel):
    """Magic-link подпись = доказательство согласия (Architecture §4).
    Отзыв не удаляет строку — история подписи сохраняется."""

    client = models.ForeignKey(
        Client, on_delete=models.CASCADE, related_name="consents"
    )
    scope = models.CharField(max_length=30, choices=ConsentScope.choices)
    consent_text_version = models.CharField(max_length=50)
    sign_token = models.UUIDField(default=uuid.uuid4, db_index=True)
    token_expires_at = models.DateTimeField()
    signed_at = models.DateTimeField(null=True, blank=True)
    ip = models.GenericIPAddressField(null=True, blank=True)
    revoked_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    objects = ConsentQuerySet.as_manager()

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return f"Согласие {self.get_scope_display()} клиента {self.client_id}"

    @classmethod
    def has_active(cls, client, scope) -> bool:
        return cls.objects.filter(client=client, scope=scope).active().exists()

    @property
    def token_expired(self) -> bool:
        return timezone.now() > self.token_expires_at
