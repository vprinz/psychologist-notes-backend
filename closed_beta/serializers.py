from rest_framework import serializers

from .models import BetaApplication


class BetaApplicationSerializer(serializers.ModelSerializer):
    class Meta:
        model = BetaApplication
        fields = [
            "id",
            "name",
            "contact",
            "sessions_per_week",
            "current_notes",
            "test_material",
            "status",
            "created_at",
        ]
        read_only_fields = ["id", "status", "created_at"]
