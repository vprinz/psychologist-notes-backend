from django.urls import path
from rest_framework.routers import DefaultRouter

from .views import ConsentViewSet, PublicConsentSignView, PublicConsentView

router = DefaultRouter()
router.register("consents", ConsentViewSet, basename="consent")

urlpatterns = router.urls + [
    path("public/consents/<uuid:token>/", PublicConsentView.as_view()),
    path("public/consents/<uuid:token>/sign/", PublicConsentSignView.as_view()),
]
