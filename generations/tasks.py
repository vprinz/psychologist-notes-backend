"""Генерация черновиков по транскрипту. Единственная точка выхода текста
во внешний AI — сюда он попадает только псевдонимизированным."""

from procrastinate.contrib.django import app

from consents.guards import consent_still_active
from core.privacy import pseudonymize
from therapy_sessions.models import Session, SessionStatus

from . import yandexgpt
from .models import Generation, GenerationType, NoteFormat

# Полный набор выходов Architecture §3; заметка — в свободном формате
DEFAULT_OUTPUTS = [
    (GenerationType.NOTE, NoteFormat.FREE),
    (GenerationType.SUMMARY, ""),
    (GenerationType.HIGHLIGHTS, ""),
    (GenerationType.DIRECTIONS, ""),
    (GenerationType.HOMEWORK, ""),
    (GenerationType.NEXT_FOCUS, ""),
]


@app.task(name="generations.generate_for_session", retry=3)
def generate_for_session(session_id: int):
    _generate_for_session(session_id)


def _generate_for_session(session_id: int):
    session = Session.objects.get(id=session_id)
    if not consent_still_active(session):
        return
    pseudonymized = pseudonymize(session.transcript.text, session.client)

    for generation_type, note_format in DEFAULT_OUTPUTS:
        if session.generations.filter(type=generation_type).exists():
            continue  # retry задачи не должен плодить дубли
        Generation.objects.create(
            therapist=session.therapist,
            session=session,
            type=generation_type,
            format=note_format,
            ai_draft=yandexgpt.generate(generation_type, note_format, pseudonymized),
        )

    session.transition_to(SessionStatus.READY)
