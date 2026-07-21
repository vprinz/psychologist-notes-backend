import json

import pytest
from rest_framework.test import APIClient

from accounts.models import Therapist
from clients.models import Client
from generations.models import Generation, GenerationType
from therapy_sessions.models import Session

NOTE_SECTIONS = {
    "risk": "Признаков риска в данной сессии не зафиксировано",
    "data": "[КЛИЕНТ] говорил про сон.",
    "assessment": "[Заполняется терапевтом]",
    "plan": "План на следующую сессию не обсуждался",
}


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
    return Session.objects.create(therapist=therapist, client=client)


@pytest.fixture
def note(therapist, session):
    return Generation.objects.create(
        therapist=therapist,
        session=session,
        type=GenerationType.NOTE,
        ai_draft=json.dumps(NOTE_SECTIONS, ensure_ascii=False),
    )


@pytest.fixture
def homework(therapist, session):
    return Generation.objects.create(
        therapist=therapist,
        session=session,
        type=GenerationType.HOMEWORK,
        ai_draft="Домашнее задание в этой сессии не обсуждалось.",
    )


def test_list_by_session_returns_structured_note(api, note):
    response = api.get(f"/api/generations/?session={note.session_id}")
    assert response.status_code == 200
    data = response.json()
    assert len(data) == 1
    assert data[0]["type"] == "note"
    assert data[0]["ai_draft"] == NOTE_SECTIONS
    assert "черновик" in data[0]["disclaimer"].lower()


def test_homework_is_returned_as_plain_text(api, homework):
    response = api.get(f"/api/generations/{homework.id}/")
    assert response.status_code == 200
    assert response.json()["ai_draft"] == "Домашнее задание в этой сессии не обсуждалось."


def test_edit_note_stores_sections_and_marks_edited(api, note):
    edited = {**NOTE_SECTIONS, "assessment": "Заметный сдвиг по теме сна."}
    response = api.patch(
        f"/api/generations/{note.id}/",
        {"edited_text": edited},
        format="json",
    )
    assert response.status_code == 200
    note.refresh_from_db()
    assert json.loads(note.edited_text) == edited
    assert note.status == "edited"
    assert json.loads(note.ai_draft) == NOTE_SECTIONS  # ai_draft неизменяем


def test_edit_homework_stores_text(api, homework):
    response = api.patch(
        f"/api/generations/{homework.id}/",
        {"edited_text": "Вести дневник сна неделю."},
        format="json",
    )
    assert response.status_code == 200
    homework.refresh_from_db()
    assert homework.edited_text == "Вести дневник сна неделю."
    assert homework.status == "edited"


def test_ai_draft_is_immutable_via_api(api, note):
    api.patch(
        f"/api/generations/{note.id}/",
        {"ai_draft": {"data": "взлом"}},
        format="json",
    )
    note.refresh_from_db()
    assert json.loads(note.ai_draft) == NOTE_SECTIONS


def test_foreign_generation_is_404(note, db):
    stranger = Therapist.objects.create_user(email="b@example.com", password="x-123")
    api_b = APIClient()
    api_b.force_authenticate(stranger)
    assert api_b.get(f"/api/generations/{note.id}/").status_code == 404
    assert (
        api_b.patch(
            f"/api/generations/{note.id}/", {"edited_text": {"data": "x"}}, format="json"
        ).status_code
        == 404
    )
