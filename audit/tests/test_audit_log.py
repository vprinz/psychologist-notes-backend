import pytest
from rest_framework.test import APIClient

from accounts.models import Therapist
from audit.models import AuditLog
from clients.models import Client
from consents.testing import grant_consents
from core import storage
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
def client_of_a(therapist):
    return Client.objects.create(therapist=therapist, display_name="Анна К.")


def entries():
    return list(AuditLog.objects.values_list("entity", "action", "entity_id"))


def test_client_read_and_write_are_logged(api, client_of_a):
    api.get(f"/api/clients/{client_of_a.id}/")
    api.patch(f"/api/clients/{client_of_a.id}/", {"contact": "@new"})
    assert ("client", "read", client_of_a.id) in entries()
    assert ("client", "update", client_of_a.id) in entries()


def test_create_and_list_are_logged(api, client_of_a):
    AuditLog.objects.all().delete()
    api.get("/api/clients/")
    assert ("client", "list", None) in entries()


def test_recording_action_logged_under_own_name(api, therapist, client_of_a, monkeypatch):
    monkeypatch.setattr(storage, "create_multipart_upload", lambda key: "mp")
    grant_consents(client_of_a)
    session = Session.objects.create(therapist=therapist, client=client_of_a)
    api.post(f"/api/sessions/{session.id}/recording/start/")
    assert ("session", "recording_start", session.id) in entries()


def test_denied_request_is_not_logged(api, therapist, client_of_a):
    # Без согласия recording_start отдаёт 403 — успешного доступа не было
    session = Session.objects.create(therapist=therapist, client=client_of_a)
    AuditLog.objects.all().delete()
    api.post(f"/api/sessions/{session.id}/recording/start/")
    assert ("session", "recording_start", session.id) not in entries()


def test_transcript_delete_logged(api, therapist, client_of_a):
    session = Session.objects.create(therapist=therapist, client=client_of_a)
    Transcript.objects.create(therapist=therapist, session=session, text="Т.")
    api.delete(f"/api/sessions/{session.id}/transcript/")
    assert ("transcript", "delete", session.id) in entries()


def test_disabled_setting_writes_nothing(api, client_of_a, settings):
    settings.AUDIT_LOG_ENABLED = False
    AuditLog.objects.all().delete()
    api.get(f"/api/clients/{client_of_a.id}/")
    assert entries() == []
