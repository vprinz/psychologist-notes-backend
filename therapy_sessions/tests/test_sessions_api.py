import pytest
from rest_framework.test import APIClient

from accounts.models import Therapist
from clients.models import Client
from therapy_sessions.models import Session


@pytest.fixture
def therapist_a(db):
    return Therapist.objects.create_user(email="a@example.com", password="pass-a-123")


@pytest.fixture
def therapist_b(db):
    return Therapist.objects.create_user(email="b@example.com", password="pass-b-123")


@pytest.fixture
def api_a(therapist_a):
    client = APIClient()
    client.force_authenticate(therapist_a)
    return client


@pytest.fixture
def api_b(therapist_b):
    client = APIClient()
    client.force_authenticate(therapist_b)
    return client


@pytest.fixture
def client_of_a(therapist_a):
    return Client.objects.create(therapist=therapist_a, display_name="Анна К.")


@pytest.fixture
def client_of_b(therapist_b):
    return Client.objects.create(therapist=therapist_b, display_name="Пётр С.")


def test_requires_auth(db):
    assert APIClient().get("/api/sessions/").status_code == 403


def test_create_session(api_a, therapist_a, client_of_a):
    response = api_a.post("/api/sessions/", {"client": client_of_a.id})
    assert response.status_code == 201
    data = response.json()
    assert data["status"] == "recording"
    assert data["format"] == "online"
    session = Session.objects.get(id=data["id"])
    assert session.therapist == therapist_a


def test_cannot_create_session_for_foreign_client(api_a, client_of_b):
    response = api_a.post("/api/sessions/", {"client": client_of_b.id})
    assert response.status_code == 400


def test_status_is_read_only_via_api(api_a, client_of_a):
    response = api_a.post(
        "/api/sessions/", {"client": client_of_a.id, "status": "ready"}
    )
    assert response.status_code == 201
    assert response.json()["status"] == "recording"


def test_history_filtered_by_client(api_a, therapist_a, client_of_a):
    other_client = Client.objects.create(therapist=therapist_a, display_name="Мария")
    session = Session.objects.create(therapist=therapist_a, client=client_of_a)
    Session.objects.create(therapist=therapist_a, client=other_client)

    response = api_a.get(f"/api/sessions/?client={client_of_a.id}")
    assert [s["id"] for s in response.json()] == [session.id]
    assert len(api_a.get("/api/sessions/").json()) == 2


def test_foreign_session_is_404(api_b, therapist_a, client_of_a):
    session = Session.objects.create(therapist=therapist_a, client=client_of_a)
    assert api_b.get(f"/api/sessions/{session.id}/").status_code == 404
    assert api_b.get("/api/sessions/").json() == []
