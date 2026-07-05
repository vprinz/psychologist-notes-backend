from django.urls import path

from .views import SessionTranscriptView

urlpatterns = [
    path("sessions/<int:session_id>/transcript/", SessionTranscriptView.as_view()),
]
