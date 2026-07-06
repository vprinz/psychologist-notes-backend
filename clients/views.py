from rest_framework import viewsets

from audit.mixins import AuditLogMixin
from core.viewsets import TenantViewSetMixin

from .models import Client
from .serializers import ClientSerializer


class ClientViewSet(AuditLogMixin, TenantViewSetMixin, viewsets.ModelViewSet):
    queryset = Client.objects.all()
    serializer_class = ClientSerializer
    audit_entity = "client"
