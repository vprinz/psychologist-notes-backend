from rest_framework import viewsets

from core.viewsets import TenantViewSetMixin

from .models import Client
from .serializers import ClientSerializer


class ClientViewSet(TenantViewSetMixin, viewsets.ModelViewSet):
    queryset = Client.objects.all()
    serializer_class = ClientSerializer
