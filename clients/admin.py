from django.contrib import admin
from django.core.exceptions import ObjectDoesNotExist
from django.urls import reverse
from django.utils.html import format_html

from consents.models import Consent
from therapy_sessions.models import Session
from .models import Client


def admin_change_link(obj, label):
    url = reverse(
        f"admin:{obj._meta.app_label}_{obj._meta.model_name}_change",
        args=[obj.pk],
    )
    return format_html('<a href="{}">{}</a>', url, label)


class ConsentInline(admin.TabularInline):
    model = Consent
    extra = 0
    can_delete = False
    show_change_link = True
    fields = [
        "open_consent",
        "scope",
        "active_state",
        "consent_text_version",
        "signed_at",
        "revoked_at",
        "token_expires_at",
    ]
    readonly_fields = fields
    ordering = ["-created_at"]

    @admin.display(description="Согласие")
    def open_consent(self, obj):
        return admin_change_link(obj, f"#{obj.pk}")

    @admin.display(description="Состояние")
    def active_state(self, obj):
        if obj.revoked_at:
            return "Отозвано"
        if obj.signed_at:
            return "Активно"
        if obj.token_expired:
            return "Ссылка истекла"
        return "Ожидает подписи"

    def has_add_permission(self, request, obj=None):
        return False


class SessionInline(admin.TabularInline):
    model = Session
    extra = 0
    can_delete = False
    show_change_link = True
    fields = [
        "open_session",
        "status",
        "format",
        "started_at",
        "audio_state",
        "transcript_state",
        "generation_count",
    ]
    readonly_fields = fields
    ordering = ["-started_at"]

    def get_queryset(self, request):
        return (
            super()
            .get_queryset(request)
            .select_related("audio_artifact", "transcript")
            .prefetch_related("generations")
        )

    @admin.display(description="Сессия")
    def open_session(self, obj):
        return admin_change_link(obj, f"#{obj.pk}")

    @admin.display(description="Аудио")
    def audio_state(self, obj):
        try:
            return obj.audio_artifact.get_status_display()
        except ObjectDoesNotExist:
            return "Нет"

    @admin.display(description="Транскрипт")
    def transcript_state(self, obj):
        try:
            transcript = obj.transcript
        except ObjectDoesNotExist:
            return "Нет"
        if transcript.deleted_at:
            return "Удалён"
        return "Есть"

    @admin.display(description="Черновики")
    def generation_count(self, obj):
        return obj.generations.count()

    def has_add_permission(self, request, obj=None):
        return False


@admin.register(Client)
class ClientAdmin(admin.ModelAdmin):
    list_display = ["display_name", "therapist", "created_at"]
    list_filter = ["therapist"]
    list_select_related = ["therapist"]
    inlines = [ConsentInline, SessionInline]
