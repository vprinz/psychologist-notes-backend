from django.contrib import admin

from .models import Client


@admin.register(Client)
class ClientAdmin(admin.ModelAdmin):
    list_display = ["display_name", "therapist", "created_at"]
    list_filter = ["therapist"]
