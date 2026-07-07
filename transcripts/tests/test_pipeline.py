import pytest
from django.utils import timezone

from accounts.models import Therapist
from clients.models import Client
from consents.testing import grant_consents
from core import storage
from therapy_sessions.models import (
    AudioArtifact,
    AudioArtifactStatus,
    Session,
    SessionStatus,
)
from transcripts import speechkit
from transcripts.models import Transcript
from transcripts.tasks import _transcribe_session


@pytest.fixture
def uploaded_session(db):
    """Сессия сразу после finalize: uploading, аудио собрано в хранилище."""
    therapist = Therapist.objects.create_user(email="a@example.com", password="x-123")
    client = Client.objects.create(therapist=therapist, display_name="Анна К.")
    grant_consents(client)
    session = Session.objects.create(therapist=therapist, client=client)
    session.transition_to(SessionStatus.UPLOADING)
    AudioArtifact.objects.create(
        therapist=therapist,
        session=session,
        object_key=f"sessions/{session.id}/audio.webm",
        multipart_id="mp-123",
        status=AudioArtifactStatus.COMPLETED,
    )
    return session


@pytest.fixture
def deleted_keys(monkeypatch):
    keys = []
    monkeypatch.setattr(storage, "delete_object", keys.append)
    return keys


def test_mock_pipeline_stores_transcript_and_deletes_audio(
    uploaded_session, deleted_keys, settings
):
    settings.SPEECHKIT_MOCK = True
    _transcribe_session(uploaded_session.id)

    transcript = uploaded_session.transcript
    assert transcript.text == speechkit.MOCK_TRANSCRIPT
    assert transcript.therapist == uploaded_session.therapist
    assert transcript.delete_after > timezone.now()

    # Аудио transient: удалено сразу после получения транскрипта
    artifact = uploaded_session.audio_artifact
    artifact.refresh_from_db()
    assert deleted_keys == [artifact.object_key]
    assert artifact.status == AudioArtifactStatus.DELETED
    assert artifact.deleted_at is not None

    # Эстафета передана генерации
    uploaded_session.refresh_from_db()
    assert uploaded_session.status == SessionStatus.GENERATING

    from procrastinate.contrib.django.models import ProcrastinateJob

    assert ProcrastinateJob.objects.filter(
        task_name="generations.generate_for_session",
        args={"session_id": uploaded_session.id},
    ).exists()


def test_real_pipeline_remuxes_and_defers_polling(
    uploaded_session, deleted_keys, settings, monkeypatch
):
    settings.SPEECHKIT_MOCK = False
    remuxed = []
    monkeypatch.setattr(
        "core.audio.remux_webm_to_ogg",
        lambda src, dst: remuxed.append((src, dst)),
    )
    monkeypatch.setattr(storage, "presign_download", lambda key: "http://s3/audio")
    submitted_urls = []
    monkeypatch.setattr(
        speechkit, "submit", lambda url: submitted_urls.append(url) or "op-42"
    )

    _transcribe_session(uploaded_session.id)

    artifact = uploaded_session.audio_artifact
    artifact.refresh_from_db()
    # webm перепакован в ogg, ogg-ключ сохранён и именно он ушёл в SpeechKit
    assert remuxed == [(artifact.object_key, artifact.processed_key)]
    assert artifact.processed_key.endswith(".ogg")

    # Транскрипта ещё нет, аудио на месте, сессия в transcribing, poll поставлен
    assert not Transcript.objects.filter(session=uploaded_session).exists()
    assert deleted_keys == []
    uploaded_session.refresh_from_db()
    assert uploaded_session.status == SessionStatus.TRANSCRIBING

    from procrastinate.contrib.django.models import ProcrastinateJob

    job = ProcrastinateJob.objects.get(task_name="transcripts.poll_transcription")
    assert job.args == {
        "session_id": uploaded_session.id,
        "operation_id": "op-42",
        "attempt": 1,
    }


def test_remux_failure_fails_session(uploaded_session, deleted_keys, settings, monkeypatch):
    settings.SPEECHKIT_MOCK = False

    def boom(src, dst):
        raise RuntimeError("ffmpeg не смог")

    monkeypatch.setattr("core.audio.remux_webm_to_ogg", boom)

    _transcribe_session(uploaded_session.id)

    # Падение до submit не оставляет сессию висеть в transcribing
    uploaded_session.refresh_from_db()
    assert uploaded_session.status == SessionStatus.FAILED
    assert not Transcript.objects.filter(session=uploaded_session).exists()


def test_finish_deletes_both_webm_and_ogg(uploaded_session, deleted_keys):
    from transcripts.tasks import _finish

    artifact = uploaded_session.audio_artifact
    artifact.processed_key = "sessions/x/audio.ogg"
    artifact.save(update_fields=["processed_key"])
    uploaded_session.transition_to(SessionStatus.TRANSCRIBING)

    _finish(uploaded_session, "текст сессии")

    assert set(deleted_keys) == {artifact.object_key, "sessions/x/audio.ogg"}
