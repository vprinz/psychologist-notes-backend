from rest_framework import serializers

from clients.models import Client

from .models import Consent, ConsentScope


class ConsentSerializer(serializers.ModelSerializer):
    class Meta:
        model = Consent
        fields = [
            "id",
            "client",
            "scope",
            "consent_text_version",
            "signed_at",
            "revoked_at",
            "token_expires_at",
            "created_at",
        ]


class ConsentRequestSerializer(serializers.Serializer):
    client = serializers.PrimaryKeyRelatedField(queryset=Client.objects.none())
    scopes = serializers.ListField(
        child=serializers.ChoiceField(choices=ConsentScope.choices),
        allow_empty=False,
        default=lambda: list(ConsentScope.values),
    )

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        request = self.context.get("request")
        if request is not None:
            self.fields["client"].queryset = Client.objects.filter(
                therapist=request.user
            )

    def validate_scopes(self, scopes):
        return list(dict.fromkeys(scopes))
