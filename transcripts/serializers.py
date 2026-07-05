from rest_framework import serializers

from .models import Transcript


class TranscriptSerializer(serializers.ModelSerializer):
    class Meta:
        model = Transcript
        fields = ["id", "session", "text", "created_at", "delete_after"]
