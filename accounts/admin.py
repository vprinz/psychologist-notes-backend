from django.contrib import admin
from django.contrib.auth.admin import UserAdmin

from .models import Therapist


@admin.register(Therapist)
class TherapistAdmin(UserAdmin):
    ordering = ["email"]
    list_display = ["email", "is_staff", "created_at"]
    search_fields = ["email"]

    fieldsets = (
        (None, {"fields": ("email", "password")}),
        ("Права", {"fields": ("is_active", "is_staff", "is_superuser")}),
        ("Даты", {"fields": ("last_login", "created_at")}),
    )
    readonly_fields = ["last_login", "created_at"]
    add_fieldsets = (
        (None, {"classes": ("wide",), "fields": ("email", "password1", "password2")}),
    )
