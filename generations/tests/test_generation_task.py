import json

import pytest

from accounts.models import Therapist
from clients.models import Client
from consents.testing import grant_consents
from generations import yandexgpt
from generations.models import Generation, GenerationType
from generations.tasks import DEFAULT_OUTPUTS, _generate_for_session
from therapy_sessions.models import Session, SessionStatus
from transcripts.models import Transcript


@pytest.fixture
def generating_session(db):
    """Сессия сразу после транскрибации: generating, транскрипт сохранён."""
    therapist = Therapist.objects.create_user(email="a@example.com", password="x-123")
    client = Client.objects.create(
        therapist=therapist, display_name="Анна Каренина", contact="@anna_k"
    )
    grant_consents(client)
    session = Session.objects.create(therapist=therapist, client=client)
    for status in [
        SessionStatus.UPLOADING,
        SessionStatus.TRANSCRIBING,
        SessionStatus.GENERATING,
    ]:
        session.transition_to(status)
    Transcript.objects.create(
        therapist=therapist,
        session=session,
        text="Анна Каренина говорила про сон. Контакт @anna_k упоминался.",
    )
    return session


def test_generates_full_output_set(generating_session, settings):
    settings.YANDEXGPT_MOCK = True
    _generate_for_session(generating_session.id)

    generations = Generation.objects.filter(session=generating_session)
    assert generations.count() == len(DEFAULT_OUTPUTS)
    assert set(generations.values_list("type", flat=True)) == set(DEFAULT_OUTPUTS)

    note = generations.get(type=GenerationType.NOTE)
    assert note.status == "draft"
    assert set(json.loads(note.ai_draft)) == {"risk", "data", "assessment", "plan"}

    homework = generations.get(type=GenerationType.HOMEWORK)
    assert homework.ai_draft

    generating_session.refresh_from_db()
    assert generating_session.status == SessionStatus.READY


def test_only_pseudonymized_text_goes_to_ai(generating_session, settings, monkeypatch):
    settings.YANDEXGPT_MOCK = True
    sent_texts = []

    def spy(generation_type, text):
        sent_texts.append(text)
        return "черновик"

    monkeypatch.setattr(yandexgpt, "generate", spy)
    monkeypatch.setattr("generations.tasks.yandexgpt.generate", spy)
    _generate_for_session(generating_session.id)

    assert sent_texts
    for text in sent_texts:
        assert "Анна" not in text
        assert "Каренина" not in text
        assert "@anna_k" not in text
        assert "[КЛИЕНТ]" in text


def test_retry_does_not_duplicate_outputs(generating_session, settings):
    settings.YANDEXGPT_MOCK = True
    _generate_for_session(generating_session.id)
    generating_session.refresh_from_db()
    generating_session.status = SessionStatus.GENERATING
    generating_session.save(update_fields=["status"])

    _generate_for_session(generating_session.id)
    assert Generation.objects.filter(session=generating_session).count() == len(
        DEFAULT_OUTPUTS
    )
