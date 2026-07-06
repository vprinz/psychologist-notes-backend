"""Worker-side гейт: вторая линия обороны после DRF-permission."""

from therapy_sessions.models import SessionStatus

from .models import Consent, ConsentScope


def consent_still_active(session) -> bool:
    """Согласие могли отозвать, пока задача ждала в очереди.
    Внешний AI без активного согласия не вызываем — сессия падает в failed."""
    if Consent.has_active(session.client, ConsentScope.AI_PROCESSING):
        return True
    session.transition_to(SessionStatus.FAILED)
    return False
