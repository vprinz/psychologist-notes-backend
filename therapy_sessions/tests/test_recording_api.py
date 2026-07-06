import pytest
from rest_framework.test import APIClient

from accounts.models import Therapist
from clients.models import Client
from consents.testing import grant_consents
from core import storage
from therapy_sessions.models import (
    AudioArtifact,
    AudioArtifactStatus,
    Session,
    SessionStatus,
)


@pytest.fixture
def therapist(db):
    return Therapist.objects.create_user(email="a@example.com", password="pass-a-123")


@pytest.fixture
def api(therapist):
    client = APIClient()
    client.force_authenticate(therapist)
    return client


@pytest.fixture
def session(therapist):
    client = Client.objects.create(therapist=therapist, display_name="Анна К.")
    grant_consents(client)
    return Session.objects.create(therapist=therapist, client=client)


@pytest.fixture
def s3(monkeypatch):
    """Мок S3: реальный MinIO в unit-тестах не нужен."""
    state = {"parts": [], "completed": False}
    monkeypatch.setattr(storage, "create_multipart_upload", lambda key: "mp-123")
    monkeypatch.setattr(
        storage,
        "presign_upload_part",
        lambda key, upload_id, n: f"http://s3.test/{key}?partNumber={n}",
    )
    monkeypatch.setattr(storage, "list_parts", lambda key, upload_id: state["parts"])
    monkeypatch.setattr(
        storage,
        "complete_multipart_upload",
        lambda key, upload_id, parts: state.update(completed=True),
    )
    return state


def start(api, session):
    return api.post(f"/api/sessions/{session.id}/recording/start/")


def test_start_creates_artifact(api, session, s3):
    response = start(api, session)
    assert response.status_code == 200
    artifact = session.audio_artifact
    assert artifact.multipart_id == "mp-123"
    assert artifact.status == AudioArtifactStatus.UPLOADING
    assert artifact.object_key.startswith(f"sessions/{session.id}/")


def test_start_is_idempotent_for_recovery(api, session, s3):
    start(api, session)
    assert start(api, session).status_code == 200
    assert AudioArtifact.objects.filter(session=session).count() == 1


def test_start_rejected_when_not_recording(api, session, s3):
    session.transition_to(SessionStatus.UPLOADING)
    assert start(api, session).status_code == 409


def test_parts_returns_presigned_urls(api, session, s3):
    start(api, session)
    response = api.post(
        f"/api/sessions/{session.id}/recording/parts/",
        {"part_numbers": [1, 2]},
        format="json",
    )
    assert response.status_code == 200
    assert "partNumber=1" in response.json()["urls"]["1"]
    assert "partNumber=2" in response.json()["urls"]["2"]


def test_parts_before_start_is_conflict(api, session, s3):
    response = api.post(
        f"/api/sessions/{session.id}/recording/parts/",
        {"part_numbers": [1]},
        format="json",
    )
    assert response.status_code == 409


def test_finalize_happy_path(api, session, s3):
    start(api, session)
    s3["parts"] = [
        {"PartNumber": 1, "ETag": "e1"},
        {"PartNumber": 2, "ETag": "e2"},
    ]
    response = api.post(
        f"/api/sessions/{session.id}/recording/finalize/",
        {"parts_count": 2},
        format="json",
    )
    assert response.status_code == 200
    assert s3["completed"]
    session.refresh_from_db()
    assert session.status == SessionStatus.UPLOADING
    assert session.audio_artifact.status == AudioArtifactStatus.COMPLETED


def test_finalize_reports_missing_parts(api, session, s3):
    start(api, session)
    s3["parts"] = [{"PartNumber": 1, "ETag": "e1"}, {"PartNumber": 3, "ETag": "e3"}]
    response = api.post(
        f"/api/sessions/{session.id}/recording/finalize/",
        {"parts_count": 3},
        format="json",
    )
    assert response.status_code == 400
    assert response.json()["missing_parts"] == [2]
    assert not s3["completed"]
    session.refresh_from_db()
    assert session.status == SessionStatus.RECORDING


def test_finalize_twice_is_conflict(api, session, s3):
    start(api, session)
    s3["parts"] = [{"PartNumber": 1, "ETag": "e1"}]
    api.post(
        f"/api/sessions/{session.id}/recording/finalize/",
        {"parts_count": 1},
        format="json",
    )
    response = api.post(
        f"/api/sessions/{session.id}/recording/finalize/",
        {"parts_count": 1},
        format="json",
    )
    assert response.status_code == 409


def test_foreign_session_recording_is_404(session, s3, db):
    stranger = Therapist.objects.create_user(email="b@example.com", password="x-123")
    api_b = APIClient()
    api_b.force_authenticate(stranger)
    assert start(api_b, session).status_code == 404
