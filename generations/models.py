from django.db import models

from core.fields import EncryptedTextField
from core.models import TenantModel
from therapy_sessions.models import Session


class GenerationType(models.TextChoices):
    NOTE = "note", "Черновик заметки"
    SUMMARY = "summary", "Summary"
    HIGHLIGHTS = "highlights", "Highlights"
    DIRECTIONS = "directions", "Направления работы"
    HOMEWORK = "homework", "Домашнее задание"
    NEXT_FOCUS = "next_focus", "Фокус следующей сессии"


class NoteFormat(models.TextChoices):
    FREE = "free", "Свободный"
    SOAP = "soap", "SOAP"
    DAP = "dap", "DAP"
    BIRP = "birp", "BIRP"
    GIRP = "girp", "GIRP"


class GenerationStatus(models.TextChoices):
    DRAFT = "draft", "Черновик"
    EDITED = "edited", "Отредактировано"


class Generation(TenantModel):
    """Черновик AI и правка специалиста — раздельно (Architecture §4)."""

    session = models.ForeignKey(
        Session, on_delete=models.CASCADE, related_name="generations"
    )
    type = models.CharField(max_length=20, choices=GenerationType.choices)
    format = models.CharField(
        max_length=10, choices=NoteFormat.choices, blank=True, default=""
    )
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
