from django.contrib import admin

from .models import BetaApplication


@admin.register(BetaApplication)
class BetaApplicationAdmin(admin.ModelAdmin):
    list_display = [
        "name",
        "contact",
        "sessions_per_week",
        "current_notes",
        "test_material",
        "status",
        "created_at",
    ]
    list_filter = ["status", "sessions_per_week", "test_material", "current_notes"]
    list_editable = ["status"]
    search_fields = ["name", "contact"]
    ordering = ["-created_at"]
    # Заявки создаются только через публичный API; редактируется лишь статус.
    readonly_fields = [
        "name",
        "contact",
        "sessions_per_week",
        "current_notes",
        "test_material",
        "created_at",
    ]

    def has_add_permission(self, request):
        return False
