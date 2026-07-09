from django.urls import path

from .views import BetaApplicationCreateView

urlpatterns = [
    path("public/beta-applications/", BetaApplicationCreateView.as_view()),
]
