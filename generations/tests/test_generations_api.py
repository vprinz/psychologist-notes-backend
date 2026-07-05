import pytest
from rest_framework.test import APIClient

from accounts.models import Therapist
from clients.models import Client
from generations.models import Generation, GenerationType
from therapy_sessions.models import Session


@pytest.fixture
def therapist(db):
    return Therapist.objects.create_user(email="a@example.com", password="pass-a-123")


@pytest.fixture
def api(therapist):
    client = APIClient()
    client.force_authenticate(therapist)
    return client


@pytest.fixture
def generation(therapist):
    client = Client.objects.create(therapist=therapist, display_name="Анна К.")
    session = Session.objects.create(therapist=therapist, client=client)
    return Generation.objects.create(
        therapist=therapist,
        session=session,
        type=GenerationType.SUMMARY,
        ai_draft="Черновик summary.",
    )


def test_list_by_session(api, generation):
    response = api.get(f"/api/generations/?session={generation.session_id}")
    assert response.status_code == 200
    data = response.json()
    assert len(data) == 1
    assert data[0]["ai_draft"] == "Черновик summary."
    assert "черновик" in data[0]["disclaimer"].lower()


def test_edit_stores_separately_and_marks_edited(api, generation):
    response = api.patch(
        f"/api/generations/{generation.id}/",
        {"edited_text": "Поправленный текст."},
    )
    assert response.status_code == 200
    generation.refresh_from_db()
    assert generation.edited_text == "Поправленный текст."
    assert generation.status == "edited"
    assert generation.ai_draft == "Черновик summary."


def test_ai_draft_is_immutable_via_api(api, generation):
    api.patch(f"/api/generations/{generation.id}/", {"ai_draft": "взлом"})
    generation.refresh_from_db()
    assert generation.ai_draft == "Черновик summary."


def test_foreign_generation_is_404(generation, db):
    stranger = Therapist.objects.create_user(email="b@example.com", password="x-123")
    api_b = APIClient()
    api_b.force_authenticate(stranger)
    assert api_b.get(f"/api/generations/{generation.id}/").status_code == 404
    assert (
        api_b.patch(
            f"/api/generations/{generation.id}/", {"edited_text": "x"}
        ).status_code
        == 404
    )
