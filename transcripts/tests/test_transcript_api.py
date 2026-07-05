import pytest
from django.utils import timezone
from rest_framework.test import APIClient

from accounts.models import Therapist
from clients.models import Client
from therapy_sessions.models import Session
from transcripts.models import Transcript


@pytest.fixture
def therapist(db):
    return Therapist.objects.create_user(email="a@example.com", password="pass-a-123")


@pytest.fixture
def api(therapist):
    client = APIClient()
    client.force_authenticate(therapist)
    return client


@pytest.fixture
def transcript(therapist):
    client = Client.objects.create(therapist=therapist, display_name="Анна К.")
    session = Session.objects.create(therapist=therapist, client=client)
    return Transcript.objects.create(
        therapist=therapist, session=session, text="Текст сессии."
    )


def test_get_transcript(api, transcript):
    response = api.get(f"/api/sessions/{transcript.session_id}/transcript/")
    assert response.status_code == 200
    assert response.json()["text"] == "Текст сессии."


def test_missing_transcript_is_404(api, therapist):
    client = Client.objects.create(therapist=therapist, display_name="Пётр")
    session = Session.objects.create(therapist=therapist, client=client)
    assert api.get(f"/api/sessions/{session.id}/transcript/").status_code == 404


def test_soft_deleted_transcript_is_404(api, transcript):
    transcript.deleted_at = timezone.now()
    transcript.save()
    response = api.get(f"/api/sessions/{transcript.session_id}/transcript/")
    assert response.status_code == 404


def test_foreign_transcript_is_404(transcript, db):
    stranger = Therapist.objects.create_user(email="b@example.com", password="x-123")
    api_b = APIClient()
    api_b.force_authenticate(stranger)
    response = api_b.get(f"/api/sessions/{transcript.session_id}/transcript/")
    assert response.status_code == 404
