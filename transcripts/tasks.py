"""Пайплайн транскрибации: submit → poll → транскрипт в БД → УДАЛИТЬ аудио.

Аудио transient (CLAUDE.md): удаляется из Object Storage сразу после
получения транскрипта. Логика в plain-функциях, procrastinate-обёртки тонкие —
так тестируется без воркера.
"""

import datetime

from django.conf import settings
from django.utils import timezone
from procrastinate.contrib.django import app

from consents.guards import consent_still_active
from core import storage
from generations.tasks import generate_for_session
from therapy_sessions.models import AudioArtifactStatus, Session, SessionStatus

from . import speechkit
from .models import Transcript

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
    if session.status == SessionStatus.UPLOADING:
        session.transition_to(SessionStatus.TRANSCRIBING)

    if settings.SPEECHKIT_MOCK:
        _finish(session, speechkit.MOCK_TRANSCRIPT)
        return

    audio_url = storage.presign_download(session.audio_artifact.object_key)
    operation_id = speechkit.submit(audio_url)
    poll_transcription.configure(
        schedule_in={"seconds": POLL_INTERVAL_SECONDS}
    ).defer(session_id=session.id, operation_id=operation_id, attempt=1)


def _poll_transcription(session_id: int, operation_id: str, attempt: int):
    session = Session.objects.get(id=session_id)
    if not speechkit.is_done(operation_id):
        if attempt >= MAX_POLL_ATTEMPTS:
            session.transition_to(SessionStatus.FAILED)
            return
        poll_transcription.configure(
            schedule_in={"seconds": POLL_INTERVAL_SECONDS}
        ).defer(session_id=session_id, operation_id=operation_id, attempt=attempt + 1)
        return
    _finish(session, speechkit.fetch_result(operation_id))


def _finish(session: Session, text: str):
    Transcript.objects.create(
        therapist=session.therapist,
        session=session,
        text=text,
        delete_after=timezone.now()
        + datetime.timedelta(days=settings.TRANSCRIPT_TTL_DAYS),
    )

    artifact = session.audio_artifact
    storage.delete_object(artifact.object_key)
    artifact.status = AudioArtifactStatus.DELETED
    artifact.deleted_at = timezone.now()
    artifact.save(update_fields=["status", "deleted_at"])

    session.transition_to(SessionStatus.GENERATING)
    generate_for_session.defer(session_id=session.id)
