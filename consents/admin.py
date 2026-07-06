from django.contrib import admin

from .models import Consent


@admin.register(Consent)
class ConsentAdmin(admin.ModelAdmin):
    list_display = [
        "id",
        "client",
        "scope",
        "signed_at",
        "revoked_at",
        "consent_text_version",
    ]
    list_filter = ["scope", "therapist"]
