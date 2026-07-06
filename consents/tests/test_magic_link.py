import datetime

import pytest
from django.utils import timezone
from rest_framework.test import APIClient

from accounts.models import Therapist
from clients.models import Client
from consents.models import Consent, ConsentScope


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
def anon():
    return APIClient()


def create_request(api, client, scopes=None):
    payload = {"client": client.id}
    if scopes is not None:
        payload["scopes"] = scopes
    return api.post("/api/consents/", payload, format="json")


def test_create_request_defaults_to_all_scopes(api, client_of_a):
    response = create_request(api, client_of_a)
    assert response.status_code == 201
    data = response.json()
    assert "sign_token" in data
    assert {c["scope"] for c in data["consents"]} == set(ConsentScope.values)
    assert all(c["signed_at"] is None for c in data["consents"])


def test_public_view_shows_scopes_without_names(anon, api, client_of_a):
    token = create_request(api, client_of_a).json()["sign_token"]
    response = anon.get(f"/api/public/consents/{token}/")
    assert response.status_code == 200
    body = response.json()
    assert set(body["scopes"]) == set(ConsentScope.values)
    assert "Анна" not in str(body)


def test_sign_sets_signed_at_and_ip(anon, api, client_of_a):
    token = create_request(api, client_of_a).json()["sign_token"]
    response = anon.post(f"/api/public/consents/{token}/sign/")
    assert response.status_code == 200
    for consent in Consent.objects.filter(client=client_of_a):
        assert consent.signed_at is not None
        assert consent.ip is not None


def test_signed_token_is_gone(anon, api, client_of_a):
    token = create_request(api, client_of_a).json()["sign_token"]
    anon.post(f"/api/public/consents/{token}/sign/")
    assert anon.get(f"/api/public/consents/{token}/").status_code == 404
    assert anon.post(f"/api/public/consents/{token}/sign/").status_code == 404


def test_expired_token_is_410(anon, api, client_of_a):
    token = create_request(api, client_of_a).json()["sign_token"]
    Consent.objects.filter(sign_token=token).update(
        token_expires_at=timezone.now() - datetime.timedelta(minutes=1)
    )
    assert anon.get(f"/api/public/consents/{token}/").status_code == 410
    assert anon.post(f"/api/public/consents/{token}/sign/").status_code == 410
    assert not Consent.objects.filter(sign_token=token).active().exists()


def test_revoke(api, client_of_a):
    token = create_request(api, client_of_a).json()["sign_token"]
    APIClient().post(f"/api/public/consents/{token}/sign/")
    consent = Consent.objects.filter(client=client_of_a).first()

    response = api.post(f"/api/consents/{consent.id}/revoke/")
    assert response.status_code == 200
    consent.refresh_from_db()
    assert consent.revoked_at is not None
    # Строка не удалена — история подписи сохраняется
    assert consent.signed_at is not None


def test_foreign_client_request_is_rejected(api, db):
    stranger = Therapist.objects.create_user(email="b@example.com", password="x-123")
    foreign_client = Client.objects.create(therapist=stranger, display_name="Пётр")
    assert create_request(api, foreign_client).status_code == 400


def test_list_requires_auth_and_is_scoped(api, client_of_a, db):
    create_request(api, client_of_a)
    assert APIClient().get("/api/consents/").status_code == 403

    stranger = Therapist.objects.create_user(email="b@example.com", password="x-123")
    api_b = APIClient()
    api_b.force_authenticate(stranger)
    assert api_b.get("/api/consents/").json() == []
