from django.conf import settings
from django.db import models


class TenantModel(models.Model):
    """Базовая модель tenant-изоляции: каждая доменная таблица несёт therapist_id
    (Architecture §4). Фильтрация — через core.viewsets.TenantViewSetMixin."""

    therapist = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="%(class)ss",
    )

    class Meta:
        abstract = True
