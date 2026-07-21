import json

from rest_framework import serializers

from .models import Generation, GenerationType
from .yandexgpt import DISCLAIMER


class GenerationSerializer(serializers.ModelSerializer):
    """DAP-заметка (type=note) отдаётся структурой {risk, data, assessment,
    plan}; домашнее задание (type=homework) — строкой. В БД и то и другое
    лежит в ai_draft/edited_text (JSON-строка для note). ai_draft неизменяем —
    правка живёт в edited_text отдельно."""

    ai_draft = serializers.SerializerMethodField()
    edited_text = serializers.JSONField(required=False)
    disclaimer = serializers.SerializerMethodField()

    class Meta:
        model = Generation
        fields = [
            "id",
            "session",
            "type",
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
            "ai_draft",
            "status",
            "created_at",
        ]

    def get_disclaimer(self, obj):
        return DISCLAIMER

    def _decode(self, obj, raw):
        """JSON-секции для note, сырой текст для homework и пустых значений."""
        if obj.type == GenerationType.NOTE and raw:
            try:
                return json.loads(raw)
            except (ValueError, TypeError):
                return raw
        return raw

    def get_ai_draft(self, obj):
        return self._decode(obj, obj.ai_draft)

    def to_representation(self, obj):
        data = super().to_representation(obj)
        data["edited_text"] = self._decode(obj, obj.edited_text)
        return data

    def update(self, instance, validated_data):
        edited = validated_data.pop("edited_text", None)
        if edited is not None:
            if instance.type == GenerationType.NOTE and not isinstance(edited, str):
                edited = json.dumps(edited, ensure_ascii=False)
            instance.edited_text = edited
        for attr, value in validated_data.items():  # status приходит из view
            setattr(instance, attr, value)
        instance.save()
        return instance
