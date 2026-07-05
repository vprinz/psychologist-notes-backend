from rest_framework import mixins, viewsets

from core.viewsets import TenantViewSetMixin

from .models import Session
from .serializers import SessionSerializer


class SessionViewSet(
    TenantViewSetMixin,
    mixins.CreateModelMixin,
    mixins.ListModelMixin,
    mixins.RetrieveModelMixin,
    viewsets.GenericViewSet,
):
    """Оболочка сессий (Фаза 1): создание и история. Статусы двигают
    upload/finalize и worker (Фазы 2-4), а не клиент через API."""

    queryset = Session.objects.all()
    serializer_class = SessionSerializer

    def get_queryset(self):
        queryset = super().get_queryset()
        client_id = self.request.query_params.get("client")
        if client_id is not None:
            queryset = queryset.filter(client_id=client_id)
        return queryset
