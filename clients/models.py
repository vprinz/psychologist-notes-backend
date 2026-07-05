from django.db import models

from core.fields import EncryptedTextField
from core.models import TenantModel


class Client(TenantModel):
    display_name = EncryptedTextField()
    contact = EncryptedTextField(blank=True, default="")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return self.display_name
