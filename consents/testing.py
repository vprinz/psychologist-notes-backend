"""Хелпер для тестов других приложений: подписанные согласия одной строкой."""

from django.utils import timezone

from .models import Consent, ConsentScope


def grant_consents(client, scopes=None):
    now = timezone.now()
    return [
        Consent.objects.create(
            therapist=client.therapist,
            client=client,
            scope=scope,
            consent_text_version="test",
            token_expires_at=now,
            signed_at=now,
        )
        for scope in (scopes or ConsentScope.values)
    ]
