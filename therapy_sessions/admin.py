from django.contrib import admin

from .models import Session


@admin.register(Session)
class SessionAdmin(admin.ModelAdmin):
    list_display = ["id", "client", "therapist", "status", "format", "started_at"]
    list_filter = ["status", "therapist"]
