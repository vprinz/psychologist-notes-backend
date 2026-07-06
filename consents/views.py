import uuid

from django.conf import settings
from django.utils import timezone
from rest_framework import mixins, status, viewsets
from rest_framework.decorators import action
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView

from audit.mixins import AuditLogMixin
from core.viewsets import TenantViewSetMixin

from .models import Consent
from .serializers import ConsentRequestSerializer, ConsentSerializer


class ConsentViewSet(
    AuditLogMixin,
    TenantViewSetMixin,
    mixins.ListModelMixin,
    mixins.RetrieveModelMixin,
    viewsets.GenericViewSet,
):
    queryset = Consent.objects.all()
    serializer_class = ConsentSerializer
    audit_entity = "consent"

    def get_queryset(self):
        queryset = super().get_queryset()
        client_id = self.request.query_params.get("client")
        if client_id is not None:
            queryset = queryset.filter(client_id=client_id)
        return queryset

    def create(self, request):
        """Создаёт запрос согласия: неподписанные строки по scope с общим
        magic-link токеном. Ссылку клиенту отправляет психолог."""
        serializer = ConsentRequestSerializer(
            data=request.data, context={"request": request}
        )
        serializer.is_valid(raise_exception=True)

        token = uuid.uuid4()
        expires_at = timezone.now() + timezone.timedelta(
            days=settings.CONSENT_TOKEN_TTL_DAYS
        )
        consents = [
            Consent.objects.create(
                therapist=request.user,
                client=serializer.validated_data["client"],
                scope=scope,
                consent_text_version=settings.CONSENT_TEXT_VERSION,
                sign_token=token,
                token_expires_at=expires_at,
            )
            for scope in serializer.validated_data["scopes"]
        ]
        return Response(
            {
                "sign_token": str(token),
                "token_expires_at": expires_at.isoformat(),
                "consents": ConsentSerializer(consents, many=True).data,
            },
            status=status.HTTP_201_CREATED,
        )

    @action(detail=True, methods=["post"])
    def revoke(self, request, pk=None):
        consent = self.get_object()
        if consent.revoked_at is None:
            consent.revoked_at = timezone.now()
            consent.save(update_fields=["revoked_at"])
        return Response(ConsentSerializer(consent).data)


def _pending_consents(token):
    return Consent.objects.filter(
        sign_token=token, signed_at__isnull=True, revoked_at__isnull=True
    )


class PublicConsentView(APIView):
    """Кабинет клиента (magic-link): без аутентификации, наружу не отдаём
    никаких имён — только состав согласия."""

    permission_classes = [AllowAny]

    def get(self, request, token):
        consents = list(_pending_consents(token))
        if not consents:
            return Response(status=status.HTTP_404_NOT_FOUND)
        if consents[0].token_expired:
            return Response(
                {"detail": "Срок действия ссылки истёк."},
                status=status.HTTP_410_GONE,
            )
        return Response(
            {
                "scopes": [c.scope for c in consents],
                "consent_text_version": consents[0].consent_text_version,
            }
        )


class PublicConsentSignView(APIView):
    permission_classes = [AllowAny]

    def post(self, request, token):
        consents = list(_pending_consents(token))
        if not consents:
            return Response(status=status.HTTP_404_NOT_FOUND)
        if consents[0].token_expired:
            return Response(
                {"detail": "Срок действия ссылки истёк."},
                status=status.HTTP_410_GONE,
            )
        now = timezone.now()
        ip = request.META.get("REMOTE_ADDR")
        for consent in consents:
            consent.signed_at = now
            consent.ip = ip
            consent.save(update_fields=["signed_at", "ip"])
        return Response({"signed_scopes": [c.scope for c in consents]})
