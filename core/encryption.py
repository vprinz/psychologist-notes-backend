from django.conf import settings
from django.core.exceptions import ImproperlyConfigured


class PlaintextBackend:
    """dev/nonprod: там только синтетика, шифрование не строим (Architecture §5)."""

    def encrypt(self, value: str) -> str:
        return value

    def decrypt(self, value: str) -> str:
        return value


def get_backend():
    if settings.FIELD_ENCRYPTION_ENABLED:
        # Envelope encryption через KMS подключается срезом перед prod-деплоем.
        # Падаем громко, чтобы prod не работал молча с плоским текстом.
        raise ImproperlyConfigured(
            "FIELD_ENCRYPTION_ENABLED=true, но KMS-бэкенд ещё не реализован"
        )
    return PlaintextBackend()
