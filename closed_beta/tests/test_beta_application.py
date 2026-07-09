import pytest
from django.core.cache import cache
from rest_framework.test import APIClient

from closed_beta.models import ApplicationStatus, BetaApplication

URL = "/api/public/beta-applications/"


@pytest.fixture(autouse=True)
def clear_throttle():
    # DRF-троттлы держат счётчик в общем кэше; чистим, чтобы тесты не влияли
    # друг на друга и не ловили ложный 429.
    cache.clear()
    yield
    cache.clear()


@pytest.fixture
def anon():
    return APIClient()


def valid_payload(**overrides):
    payload = {
        "name": "Анна",
        "contact": "@anna",
        "sessions_per_week": "4_6",
        "current_notes": "notion",
        "test_material": "anonymized",
    }
    payload.update(overrides)
    return payload


def test_valid_submission_creates_application(anon, db):
    response = anon.post(URL, valid_payload(), format="json")
    assert response.status_code == 201
    body = response.json()
    assert body["status"] == ApplicationStatus.NEW
    assert "id" in body and "created_at" in body
    # ПД не эхоятся обратно
    assert "name" not in body and "contact" not in body

    application = BetaApplication.objects.get(id=body["id"])
    assert application.name == "Анна"
    assert application.status == ApplicationStatus.NEW


@pytest.mark.parametrize(
    "missing",
    ["name", "contact", "sessions_per_week", "current_notes", "test_material"],
)
def test_missing_field_is_400(anon, db, missing):
    payload = valid_payload()
    payload.pop(missing)
    response = anon.post(URL, payload, format="json")
    assert response.status_code == 400
    assert BetaApplication.objects.count() == 0


def test_unknown_enum_is_400(anon, db):
    response = anon.post(
        URL, valid_payload(sessions_per_week="every_day"), format="json"
    )
    assert response.status_code == 400
    assert BetaApplication.objects.count() == 0


def test_blank_name_is_400(anon, db):
    response = anon.post(URL, valid_payload(name=""), format="json")
    assert response.status_code == 400
    assert BetaApplication.objects.count() == 0


def test_honeypot_returns_201_without_saving(anon, db):
    response = anon.post(URL, valid_payload(website="http://spam"), format="json")
    assert response.status_code == 201
    assert BetaApplication.objects.count() == 0


def test_endpoint_requires_no_auth(anon, db):
    # Публичный endpoint: без логина и без CSRF-токена всё равно 201.
    assert anon.post(URL, valid_payload(), format="json").status_code == 201
