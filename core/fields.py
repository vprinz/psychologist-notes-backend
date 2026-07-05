from django.db import models

from .encryption import get_backend


class EncryptedTextField(models.TextField):
    """Поле для PII/спец. категории ПД: display_name, contact, транскрипты,
    генерации. Прозрачно в dev/nonprod, envelope encryption в prod."""

    def get_prep_value(self, value):
        value = super().get_prep_value(value)
        if value is None:
            return value
        return get_backend().encrypt(str(value))

    def from_db_value(self, value, expression, connection):
        if value is None:
            return value
        return get_backend().decrypt(value)
