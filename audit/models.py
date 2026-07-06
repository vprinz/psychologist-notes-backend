from django.db import models

from core.models import TenantModel


class AuditLog(TenantModel):
    """Кто, когда и что делал с клиентскими данными (Architecture §4).
    Обязателен в prod для спец. категории ПД."""

    action = models.CharField(max_length=50)
    entity = models.CharField(max_length=50)
    entity_id = models.BigIntegerField(null=True, blank=True)
    at = models.DateTimeField(auto_now_add=True)
    ip = models.GenericIPAddressField(null=True, blank=True)

    class Meta:
        ordering = ["-at"]
        indexes = [models.Index(fields=["therapist", "-at"])]

    def __str__(self):
        return f"{self.at:%Y-%m-%d %H:%M} {self.action} {self.entity}#{self.entity_id}"
