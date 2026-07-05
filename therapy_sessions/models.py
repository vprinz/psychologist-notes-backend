from django.db import models

from clients.models import Client
from core.models import TenantModel


class SessionStatus(models.TextChoices):
    RECORDING = "recording", "Запись"
    UPLOADING = "uploading", "Загрузка"
    TRANSCRIBING = "transcribing", "Транскрибация"
    GENERATING = "generating", "Генерация"
    READY = "ready", "Готово"
    FAILED = "failed", "Ошибка"


# Конечный автомат Architecture §4; failed достижим из любого рабочего статуса
ALLOWED_TRANSITIONS = {
    SessionStatus.RECORDING: {SessionStatus.UPLOADING, SessionStatus.FAILED},
    SessionStatus.UPLOADING: {SessionStatus.TRANSCRIBING, SessionStatus.FAILED},
    SessionStatus.TRANSCRIBING: {SessionStatus.GENERATING, SessionStatus.FAILED},
    SessionStatus.GENERATING: {SessionStatus.READY, SessionStatus.FAILED},
    SessionStatus.READY: set(),
    SessionStatus.FAILED: set(),
}


class SessionFormat(models.TextChoices):
    ONLINE = "online", "Онлайн"
    IN_PERSON = "in_person", "Очно"


class InvalidTransition(Exception):
    pass


class Session(TenantModel):
    client = models.ForeignKey(
        Client, on_delete=models.CASCADE, related_name="sessions"
    )
    format = models.CharField(
        max_length=20, choices=SessionFormat.choices, default=SessionFormat.ONLINE
    )
    status = models.CharField(
        max_length=20, choices=SessionStatus.choices, default=SessionStatus.RECORDING
    )
    started_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-started_at"]

    def __str__(self):
        return f"Сессия {self.id} ({self.get_status_display()})"

    def transition_to(self, new_status: SessionStatus):
        if new_status not in ALLOWED_TRANSITIONS[SessionStatus(self.status)]:
            raise InvalidTransition(f"{self.status} → {new_status} недопустим")
        self.status = new_status
        self.save(update_fields=["status"])
