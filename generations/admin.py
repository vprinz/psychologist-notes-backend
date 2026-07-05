from django.contrib import admin

from .models import Generation


@admin.register(Generation)
class GenerationAdmin(admin.ModelAdmin):
    list_display = ["id", "session", "type", "format", "status", "created_at"]
    list_filter = ["type", "status", "therapist"]
