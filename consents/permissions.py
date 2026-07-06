from rest_framework import permissions

from .models import Consent


class RequiresConsent(permissions.BasePermission):
    """Гейт согласия (CLAUDE.md): запись/обработка невозможна без активного
    (подписанного и не отозванного) согласия нужного scope. Вешается на
    object-level проверку сессии — object это Session."""

    def __init__(self, scope):
        self.scope = scope
        self.message = (
            f"Нет активного согласия клиента: {scope}. "
            "Отправьте клиенту ссылку на подпись согласия."
        )

    def has_object_permission(self, request, view, session):
        return Consent.has_active(session.client, self.scope)
