from django.contrib import admin

from .models import AudioArtifact, Session


@admin.register(Session)
class SessionAdmin(admin.ModelAdmin):
    list_display = ["id", "client", "therapist", "status", "format", "started_at"]
    list_filter = ["status", "therapist"]


@admin.register(AudioArtifact)
class AudioArtifactAdmin(admin.ModelAdmin):
    list_display = ["id", "session", "status", "created_at", "deleted_at"]
    list_filter = ["status"]
