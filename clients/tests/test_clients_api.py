import pytest
from rest_framework.test import APIClient

from accounts.models import Therapist
from clients.models import Client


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


def test_requires_auth(db):
    assert APIClient().get("/api/clients/").status_code == 403


def test_create_sets_therapist_from_session(api_a, therapist_a):
    response = api_a.post(
        "/api/clients/", {"display_name": "Пётр С.", "contact": "@petr"}
    )
    assert response.status_code == 201
    client = Client.objects.get(id=response.json()["id"])
    assert client.therapist == therapist_a


def test_cannot_smuggle_foreign_therapist_on_create(api_a, therapist_a, therapist_b):
    response = api_a.post(
        "/api/clients/", {"display_name": "Пётр С.", "therapist": therapist_b.id}
    )
    assert response.status_code == 201
    assert Client.objects.get(id=response.json()["id"]).therapist == therapist_a


def test_list_shows_only_own_clients(api_a, api_b, client_of_a):
    assert [c["id"] for c in api_a.get("/api/clients/").json()] == [client_of_a.id]
    assert api_b.get("/api/clients/").json() == []


def test_foreign_client_is_404(api_b, client_of_a):
    url = f"/api/clients/{client_of_a.id}/"
    assert api_b.get(url).status_code == 404
    assert api_b.patch(url, {"display_name": "x"}).status_code == 404
    assert api_b.delete(url).status_code == 404


def test_update_and_delete_own_client(api_a, client_of_a):
    url = f"/api/clients/{client_of_a.id}/"
    response = api_a.patch(url, {"contact": "+7 900 000-00-00"})
    assert response.status_code == 200
    assert response.json()["contact"] == "+7 900 000-00-00"

    assert api_a.delete(url).status_code == 204
    assert not Client.objects.filter(id=client_of_a.id).exists()
