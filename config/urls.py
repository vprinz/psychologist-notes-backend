from django.contrib import admin
from django.urls import include, path

from core.views import health

urlpatterns = [
    path("admin/", admin.site.urls),
    path("api/health/", health),
    path("api/auth/", include("accounts.urls")),
    path("api/", include("clients.urls")),
    path("api/", include("therapy_sessions.urls")),
    path("api/", include("transcripts.urls")),
    path("api/", include("generations.urls")),
    path("api/", include("consents.urls")),
    path("api/", include("closed_beta.urls")),
]
