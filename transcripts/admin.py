from django.contrib import admin

from .models import Transcript


@admin.register(Transcript)
class TranscriptAdmin(admin.ModelAdmin):
    list_display = ["id", "session", "therapist", "created_at", "delete_after"]
    list_filter = ["therapist"]