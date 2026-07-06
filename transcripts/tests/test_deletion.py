import datetime

import pytest
from django.utils import timezone
from rest_framework.test import APIClient

from accounts.models import Therapist
from clients.models import Client
from therapy_sessions.models import Session
from transcripts.models import Transcript
from transcripts.tasks import _cleanup_expired_transcripts


@pytest.fixture
def therapist(db):
    return Therapist.objects.create_user(email="a@example.com", password="pass-a-123")


@pytest.fixture
def api(therapist):
    client = APIClient()
    client.force_authenticate(therapist)
    return client


def make_transcript(therapist, text="Текст.", delete_after=None):
    client = Client.objects.create(therapist=therapist, display_name="Клиент")
    session = Session.objects.create(therapist=therapist, client=client)
    return Transcript.objects.create(
        therapist=therapist, session=session, text=text, delete_after=delete_after
    )


def test_manual_delete_wipes_text(api, therapist):
    transcript = make_transcript(therapist)
    response = api.delete(f"/api/sessions/{transcript.session_id}/transcript/")
    assert response.status_code == 204

    transcript.refresh_from_db()
    assert transcript.text == ""
    assert transcript.deleted_at is not None
    # После удаления транскрипт недоступен
    assert api.get(f"/api/sessions/{transcript.session_id}/transcript/").status_code == 404


def test_foreign_transcript_delete_is_404(therapist, db):
    transcript = make_transcript(therapist)
    stranger = Therapist.objects.create_user(email="b@example.com", password="x-123")
    api_b = APIClient()
    api_b.force_authenticate(stranger)
    response = api_b.delete(f"/api/sessions/{transcript.session_id}/transcript/")
    assert response.status_code == 404
    transcript.refresh_from_db()
    assert transcript.text == "Текст."


def test_ttl_cleanup_wipes_only_expired(therapist):
    now = timezone.now()
    expired = make_transcript(
        therapist, "Просроченный", now - datetime.timedelta(days=1)
    )
    fresh = make_transcript(therapist, "Свежий", now + datetime.timedelta(days=30))
    keep_forever = make_transcript(therapist, "Без TTL", None)

    assert _cleanup_expired_transcripts() == 1

    expired.refresh_from_db()
    fresh.refresh_from_db()
    keep_forever.refresh_from_db()
    assert expired.text == "" and expired.deleted_at is not None
    assert fresh.text == "Свежий" and fresh.deleted_at is None
    assert keep_forever.text == "Без TTL"


def test_ttl_cleanup_skips_already_deleted(therapist):
    transcript = make_transcript(
        therapist, "", timezone.now() - datetime.timedelta(days=1)
    )
    transcript.deleted_at = timezone.now() - datetime.timedelta(days=2)
    transcript.save()
    assert _cleanup_expired_transcripts() == 0
