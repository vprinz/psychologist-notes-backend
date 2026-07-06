from .services import record

# Стандартные действия DRF; кастомные actions (recording_start и т.п.)
# попадают в лог под собственным именем
ACTION_MAP = {
    "retrieve": "read",
    "list": "list",
    "create": "create",
    "update": "update",
    "partial_update": "update",
    "destroy": "delete",
}

METHOD_MAP = {
    "get": "read",
    "post": "create",
    "put": "update",
    "patch": "update",
    "delete": "delete",
}


class AuditLogMixin:
    """Вешается на view с клиентскими данными: успешный ответ = запись в
    audit_log. Сквозной инвариант — одним миксином, не копипастой (CLAUDE.md)."""

    audit_entity = None

    def finalize_response(self, request, response, *args, **kwargs):
        response = super().finalize_response(request, response, *args, **kwargs)
        if 200 <= response.status_code < 400:
            action = self._audit_action(request)
            if action is not None:
                record(request, self.audit_entity, action, self._audit_entity_id())
        return response

    def _audit_action(self, request):
        if request.method in ("OPTIONS", "HEAD"):
            return None
        viewset_action = getattr(self, "action", None)
        if viewset_action is not None:
            return ACTION_MAP.get(viewset_action, viewset_action)
        return METHOD_MAP.get(request.method.lower())

    def _audit_entity_id(self):
        return self.kwargs.get("pk")
