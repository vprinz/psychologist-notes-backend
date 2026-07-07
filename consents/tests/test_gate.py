import pytest
from django.utils import timezone
from rest_framework.test import APIClient

from accounts.models import Therapist
from clients.models import Client
from consents.models import Consent, ConsentScope
from consents.testing import grant_consents
from core import storage
from therapy_sessions.models import Session, SessionStatus
from transcripts.models import Transcript
from transcripts.tasks import _transcribe_session


@pytest.fixture
def therapist(db):
    return Therapist.objects.create_user(email="a@example.com", password="pass-a-123")


@pytest.fixture
def api(therapist):
    client = APIClient()
    client.force_authenticate(therapist)
    return client


@pytest.fixture
def client_of_a(therapist):
    return Client.objects.create(therapist=therapist, display_name="Анна К.")


@pytest.fixture
def session(therapist, client_of_a):
    return Session.objects.create(therapist=therapist, client=client_of_a)


@pytest.fixture
def s3(monkeypatch):
    monkeypatch.setattr(storage, "create_multipart_upload", lambda key: "mp-1")
    monkeypatch.setattr(
        storage, "presign_upload_part", lambda key, upload_id, n: "http://url"
    )
    monkeypatch.setattr(
        storage, "list_parts", lambda key, upload_id: [{"PartNumber": 1, "ETag": "e"}]
    )
    monkeypatch.setattr(
        storage, "complete_multipart_upload", lambda key, upload_id, parts: None
    )
    monkeypatch.setattr(storage, "delete_object", lambda key: None)


def start(api, session):
    return api.post(f"/api/sessions/{session.id}/recording/start/")


def test_recording_denied_without_consent(api, session, s3):
    response = start(api, session)
    assert response.status_code == 403
    assert "согласия" in response.json()["detail"]


def test_recording_denied_with_unsigned_consent(api, session, client_of_a, s3):
    Consent.objects.create(
        therapist=client_of_a.therapist,
        client=client_of_a,
        scope=ConsentScope.RECORDING,
        consent_text_version="test",
        token_expires_at=timezone.now(),
    )
    assert start(api, session).status_code == 403


def test_recording_allowed_with_signed_consent(api, session, client_of_a, s3):
    grant_consents(client_of_a, [ConsentScope.RECORDING])
    assert start(api, session).status_code == 200


def test_finalize_requires_all_scopes(api, session, client_of_a, s3):
    # recording есть, ai_processing/transcript_storage нет — пайплайн не стартует
    grant_consents(client_of_a, [ConsentScope.RECORDING])
    start(api, session)
    response = api.post(
        f"/api/sessions/{session.id}/recording/finalize/",
        {"parts_count": 1},
        format="json",
    )
    assert response.status_code == 403


def test_revoked_consent_closes_gate(api, session, client_of_a, s3):
    grant_consents(client_of_a)
    assert start(api, session).status_code == 200
    Consent.objects.filter(client=client_of_a).update(revoked_at=timezone.now())
    assert (
        api.post(f"/api/sessions/{session.id}/recording/parts/",
                 {"part_numbers": [1]}, format="json").status_code
        == 403
    )


def test_worker_guard_fails_session_if_consent_revoked(session, client_of_a, s3, settings):
    """Согласие отозвали между finalize и запуском задачи — AI не вызывается."""
    settings.SPEECHKIT_MOCK = True
    grant_consents(client_of_a)
    session.transition_to(SessionStatus.UPLOADING)
    from therapy_sessions.models import AudioArtifact

    AudioArtifact.objects.create(
        therapist=session.therapist,
        session=session,
        object_key="k",
        multipart_id="m",
    )
    Consent.objects.filter(client=client_of_a).update(revoked_at=timezone.now())

    _transcribe_session(session.id)

    session.refresh_from_db()
    assert session.status == SessionStatus.FAILED
    assert not Transcript.objects.filter(session=session).exists()
