from django.db import models

from core.fields import EncryptedTextField
from core.models import TenantModel
from therapy_sessions.models import Session


class GenerationType(models.TextChoices):
    NOTE = "note", "Черновик заметки (DAP)"
    HOMEWORK = "homework", "Домашнее задание"


class GenerationStatus(models.TextChoices):
    DRAFT = "draft", "Черновик"
    EDITED = "edited", "Отредактировано"


class Generation(TenantModel):
    """Черновик AI и правка специалиста — раздельно (Architecture §4).

    Заметка (type=note) — единственный формат DAP; ai_draft/edited_text хранят
    JSON-объект секций {risk, data, assessment, plan}. Домашнее задание
    (type=homework) — обычный текст. Разбор — в GenerationSerializer.
    """

    session = models.ForeignKey(
        Session, on_delete=models.CASCADE, related_name="generations"
    )
    type = models.CharField(max_length=20, choices=GenerationType.choices)
    ai_draft = EncryptedTextField()
    edited_text = EncryptedTextField(blank=True, default="")
    status = models.CharField(
        max_length=10,
        choices=GenerationStatus.choices,
        default=GenerationStatus.DRAFT,
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["session_id", "id"]

    def __str__(self):
        return f"{self.get_type_display()} сессии {self.session_id}"
