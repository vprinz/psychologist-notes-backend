import pytest
from rest_framework.test import APIClient

from accounts.models import Therapist

EMAIL = "psy@example.com"
PASSWORD = "correct-horse-battery"


@pytest.fixture
def therapist(db):
    return Therapist.objects.create_user(email=EMAIL, password=PASSWORD)


@pytest.fixture
def client():
    return APIClient()


def test_csrf_endpoint_sets_cookie(client, db):
    response = client.get("/api/auth/csrf/")
    assert response.status_code == 200
    assert "csrftoken" in response.cookies


def test_login_success(client, therapist):
    response = client.post(
        "/api/auth/login/", {"email": EMAIL, "password": PASSWORD}
    )
    assert response.status_code == 200
    assert response.json() == {"id": therapist.id, "email": EMAIL}
    assert "sessionid" in response.cookies


def test_login_wrong_password(client, therapist):
    response = client.post(
        "/api/auth/login/", {"email": EMAIL, "password": "wrong"}
    )
    assert response.status_code == 400
    assert "sessionid" not in response.cookies


def test_login_unknown_email(client, db):
    response = client.post(
        "/api/auth/login/", {"email": "nobody@example.com", "password": "x"}
    )
    assert response.status_code == 400


def test_me_requires_auth(client, db):
    response = client.get("/api/auth/me/")
    assert response.status_code == 403


def test_me_after_login(client, therapist):
    client.post("/api/auth/login/", {"email": EMAIL, "password": PASSWORD})
    response = client.get("/api/auth/me/")
    assert response.status_code == 200
    assert response.json()["email"] == EMAIL


def test_logout(client, therapist):
    client.post("/api/auth/login/", {"email": EMAIL, "password": PASSWORD})
    response = client.post("/api/auth/logout/")
    assert response.status_code == 204
    assert client.get("/api/auth/me/").status_code == 403
