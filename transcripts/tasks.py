"""Пайплайн транскрибации: submit → poll → транскрипт в БД → УДАЛИТЬ аудио.

Аудио transient (CLAUDE.md): удаляется из Object Storage сразу после
получения транскрипта. Логика в plain-функциях, procrastinate-обёртки тонкие —
так тестируется без воркера.
"""

import datetime
import logging

from django.conf import settings
from django.utils import timezone
from procrastinate.contrib.django import app

from consents.guards import consent_still_active
from core import audio, storage
from generations.tasks import generate_for_session
from therapy_sessions.models import AudioArtifactStatus, Session, SessionStatus

from . import speechkit
from .models import Transcript

logger = logging.getLogger(__name__)

POLL_INTERVAL_SECONDS = 30
MAX_POLL_ATTEMPTS = 60  # ~30 минут на длинную сессию


@app.periodic(cron="0 * * * *")
@app.task(name="transcripts.cleanup_expired_transcripts")
def cleanup_expired_transcripts(timestamp: int):
    _cleanup_expired_transcripts()


def _cleanup_expired_transcripts() -> int:
    """TTL-уборщик (Architecture §5): по истечении delete_after текст
    стирается так же, как при ручном удалении."""
    now = timezone.now()
    expired = Transcript.objects.filter(
        deleted_at__isnull=True, delete_after__isnull=False, delete_after__lt=now
    )
    count = 0
    for transcript in expired:
        transcript.text = ""
        transcript.deleted_at = now
        transcript.save(update_fields=["text", "deleted_at"])
        count += 1
    return count


@app.task(name="transcripts.transcribe_session", retry=3)
def transcribe_session(session_id: int):
    _transcribe_session(session_id)


@app.task(name="transcripts.poll_transcription", retry=3)
def poll_transcription(session_id: int, operation_id: str, attempt: int = 1):
    _poll_transcription(session_id, operation_id, attempt)


def _transcribe_session(session_id: int):
    session = Session.objects.get(id=session_id)
    if not consent_still_active(session):
        return

    if settings.SPEECHKIT_MOCK:
        if session.status == SessionStatus.UPLOADING:
            session.transition_to(SessionStatus.TRANSCRIBING)
        _finish(session, speechkit.MOCK_TRANSCRIPT)
        return

    # Перепаковка webm→ogg и постановка в SpeechKit — до перехода в transcribing:
    # если что-то падает, сессия честно уходит в failed, а не виснет
    try:
        artifact = session.audio_artifact
        ogg_key = _ogg_key(artifact.object_key)
        audio.remux_webm_to_ogg(artifact.object_key, ogg_key)
        artifact.processed_key = ogg_key
        artifact.save(update_fields=["processed_key"])
        operation_id = speechkit.submit(storage.presign_download(ogg_key))
    except Exception:
        logger.exception("Транскрибация сессии %s не стартовала", session_id)
        session.transition_to(SessionStatus.FAILED)
        return

    if session.status == SessionStatus.UPLOADING:
        session.transition_to(SessionStatus.TRANSCRIBING)
    poll_transcription.configure(
        schedule_in={"seconds": POLL_INTERVAL_SECONDS}
    ).defer(session_id=session.id, operation_id=operation_id, attempt=1)


def _ogg_key(object_key: str) -> str:
    return object_key.rsplit(".", 1)[0] + ".ogg"


def _poll_transcription(session_id: int, operation_id: str, attempt: int):
    session = Session.objects.get(id=session_id)
    try:
        done = speechkit.is_done(operation_id)
        text = speechkit.fetch_result(operation_id) if done else None
    except Exception:
        logger.exception("Опрос SpeechKit для сессии %s упал", session_id)
        session.transition_to(SessionStatus.FAILED)
        return

    if not done:
        if attempt >= MAX_POLL_ATTEMPTS:
            session.transition_to(SessionStatus.FAILED)
            return
        poll_transcription.configure(
            schedule_in={"seconds": POLL_INTERVAL_SECONDS}
        ).defer(session_id=session_id, operation_id=operation_id, attempt=attempt + 1)
        return
    _finish(session, text)


def _finish(session: Session, text: str):
    Transcript.objects.create(
        therapist=session.therapist,
        session=session,
        text=text,
        delete_after=timezone.now()
        + datetime.timedelta(days=settings.TRANSCRIPT_TTL_DAYS),
    )

    # Аудио transient: и оригинал webm, и перепакованный ogg
    artifact = session.audio_artifact
    storage.delete_object(artifact.object_key)
    if artifact.processed_key:
        storage.delete_object(artifact.processed_key)
    artifact.status = AudioArtifactStatus.DELETED
    artifact.deleted_at = timezone.now()
    artifact.save(update_fields=["status", "deleted_at"])

    session.transition_to(SessionStatus.GENERATING)
    generate_for_session.defer(session_id=session.id)
