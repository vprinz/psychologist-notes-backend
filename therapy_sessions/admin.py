from django.contrib import admin
from django.urls import reverse
from django.utils.html import format_html

from generations.models import Generation
from transcripts.models import Transcript
from .models import AudioArtifact, Session


def admin_change_link(obj, label):
    url = reverse(
        f"admin:{obj._meta.app_label}_{obj._meta.model_name}_change",
        args=[obj.pk],
    )
    return format_html('<a href="{}">{}</a>', url, label)


class AudioArtifactInline(admin.StackedInline):
    model = AudioArtifact
    extra = 0
    max_num = 1
    can_delete = False
    show_change_link = True
    classes = ["collapse"]
    fields = [
        "open_audio_artifact",
        "status",
        "object_key",
        "multipart_id",
        "created_at",
        "deleted_at",
    ]
    readonly_fields = fields

    @admin.display(description="Аудио")
    def open_audio_artifact(self, obj):
        return admin_change_link(obj, f"#{obj.pk}")

    def has_add_permission(self, request, obj=None):
        return False


class TranscriptInline(admin.StackedInline):
    model = Transcript
    extra = 0
    max_num = 1
    can_delete = False
    show_change_link = True
    classes = ["collapse"]
    fields = [
        "open_transcript",
        "created_at",
        "delete_after",
        "deleted_at",
        "text",
    ]
    readonly_fields = fields

    @admin.display(description="Транскрипт")
    def open_transcript(self, obj):
        return admin_change_link(obj, f"#{obj.pk}")

    def has_add_permission(self, request, obj=None):
        return False


class GenerationInline(admin.StackedInline):
    model = Generation
    extra = 0
    can_delete = False
    show_change_link = True
    classes = ["collapse"]
    fields = [
        "open_generation",
        "type",
        "format",
        "status",
        "created_at",
        "ai_draft",
        "edited_text",
    ]
    readonly_fields = fields
    ordering = ["id"]

    @admin.display(description="Черновик")
    def open_generation(self, obj):
        return admin_change_link(obj, f"#{obj.pk}")

    def has_add_permission(self, request, obj=None):
        return False


@admin.register(Session)
class SessionAdmin(admin.ModelAdmin):
    list_display = ["id", "client", "therapist", "status", "format", "started_at"]
    list_filter = ["status", "therapist"]
    list_select_related = ["client", "therapist"]
    inlines = [AudioArtifactInline, TranscriptInline, GenerationInline]


@admin.register(AudioArtifact)
class AudioArtifactAdmin(admin.ModelAdmin):
    list_display = ["id", "session", "status", "created_at", "deleted_at"]
    list_filter = ["status"]
    list_select_related = ["session", "therapist"]
