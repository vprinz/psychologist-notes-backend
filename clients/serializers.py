from rest_framework import serializers

from .models import Client


class ClientSerializer(serializers.ModelSerializer):
    class Meta:
        model = Client
        fields = ["id", "display_name", "contact", "created_at"]
        read_only_fields = ["id", "created_at"]
