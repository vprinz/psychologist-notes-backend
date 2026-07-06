from django.conf import settings

from .models import AuditLog


def record(request, entity: str, action: str, entity_id=None):
    if not settings.AUDIT_LOG_ENABLED:
        return
    if not getattr(request.user, "is_authenticated", False):
        return
    try:
        entity_id = int(entity_id) if entity_id is not None else None
    except (TypeError, ValueError):
        entity_id = None
    AuditLog.objects.create(
        therapist=request.user,
        entity=entity,
        action=action,
        entity_id=entity_id,
        ip=request.META.get("REMOTE_ADDR"),
    )
