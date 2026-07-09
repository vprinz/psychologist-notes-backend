from rest_framework import generics, status
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.throttling import ScopedRateThrottle

from .models import BetaApplication
from .serializers import BetaApplicationSerializer


class BetaApplicationCreateView(generics.CreateAPIView):
    """Публичный приём заявок на beta с лендинга.

    Без аутентификации (как публичные consent-endpoint'ы): для
    неаутентифицированного кросс-доменного запроса SessionAuthentication
    CSRF не требует. От спама — троттлинг по IP + honeypot-поле.
    """

    queryset = BetaApplication.objects.all()
    serializer_class = BetaApplicationSerializer
    permission_classes = [AllowAny]
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "beta"

    def create(self, request, *args, **kwargs):
        # Honeypot: реальная форма поле `website` не заполняет. Если оно
        # пришло непустым — это бот: отвечаем 201 без записи, не палим ловушку.
        if request.data.get("website"):
            return Response(status=status.HTTP_201_CREATED)

        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        instance = serializer.save()
        # Не эхоим ПД обратно — только служебные поля.
        return Response(
            {
                "id": instance.id,
                "status": instance.status,
                "created_at": instance.created_at.isoformat(),
            },
            status=status.HTTP_201_CREATED,
        )
