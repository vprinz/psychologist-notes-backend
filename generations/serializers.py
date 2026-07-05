from rest_framework import serializers

from .models import Generation
from .yandexgpt import DISCLAIMER


class GenerationSerializer(serializers.ModelSerializer):
    disclaimer = serializers.SerializerMethodField()

    class Meta:
        model = Generation
        fields = [
            "id",
            "session",
            "type",
            "format",
            "ai_draft",
            "edited_text",
            "status",
            "created_at",
            "disclaimer",
        ]
        read_only_fields = [
            "id",
            "session",
            "type",
            "format",
            "ai_draft",
            "status",
            "created_at",
        ]

    def get_disclaimer(self, obj):
        return DISCLAIMER
