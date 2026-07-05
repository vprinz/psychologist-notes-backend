class TenantViewSetMixin:
    """Обязателен для всех viewsets над TenantModel: queryset всегда сужен до
    текущего психолога, therapist проставляется на создании и не приходит
    из тела запроса. «Забыл отфильтровать» = privacy-инцидент (CLAUDE.md)."""

    def get_queryset(self):
        return super().get_queryset().filter(therapist=self.request.user)

    def perform_create(self, serializer):
        serializer.save(therapist=self.request.user)
