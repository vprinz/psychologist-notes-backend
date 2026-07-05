from rest_framework import serializers

from clients.models import Client

from .models import Session


class SessionSerializer(serializers.ModelSerializer):
    client = serializers.PrimaryKeyRelatedField(queryset=Client.objects.none())

    class Meta:
        model = Session
        fields = ["id", "client", "format", "status", "started_at"]
        read_only_fields = ["id", "status", "started_at"]

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        request = self.context.get("request")
        if request is not None:
            # Чужого клиента нельзя ни указать при создании, ни увидеть в ошибке
            self.fields["client"].queryset = Client.objects.filter(
                therapist=request.user
            )
