import datetime

import pytest
from django.utils import timezone

from accounts.models import Therapist
from clients.models import Client
from core import storage
from therapy_sessions.models import AudioArtifact, AudioArtifactStatus, Session
from therapy_sessions.tasks import _cleanup_orphaned_audio


@pytest.fixture
def therapist(db):
    return Therapist.objects.create_user(email="a@example.com", password="x-123")


@pytest.fixture
def s3_calls(monkeypatch):
    calls = {"deleted": [], "aborted": []}
    monkeypatch.setattr(storage, "delete_object", calls["deleted"].append)
    monkeypatch.setattr(
        storage,
        "abort_multipart_upload",
        lambda key, upload_id: calls["aborted"].append(key),
    )
    return calls


def make_artifact(therapist, status, age_hours):
    client = Client.objects.create(therapist=therapist, display_name="Клиент")
    session = Session.objects.create(therapist=therapist, client=client)
    artifact = AudioArtifact.objects.create(
        therapist=therapist,
        session=session,
        object_key=f"sessions/{session.id}/a.webm",
        multipart_id="mp",
        status=status,
    )
    AudioArtifact.objects.filter(id=artifact.id).update(
        created_at=timezone.now() - datetime.timedelta(hours=age_hours)
    )
    artifact.refresh_from_db()
    return artifact


def test_old_completed_artifact_is_deleted(therapist, s3_calls):
    artifact = make_artifact(therapist, AudioArtifactStatus.COMPLETED, age_hours=48)
    assert _cleanup_orphaned_audio() == 1
    artifact.refresh_from_db()
    assert artifact.status == AudioArtifactStatus.DELETED
    assert s3_calls["deleted"] == [artifact.object_key]


def test_old_uploading_artifact_gets_abort(therapist, s3_calls):
    artifact = make_artifact(therapist, AudioArtifactStatus.UPLOADING, age_hours=48)
    assert _cleanup_orphaned_audio() == 1
    artifact.refresh_from_db()
    assert artifact.status == AudioArtifactStatus.DELETED
    assert s3_calls["aborted"] == [artifact.object_key]
    assert s3_calls["deleted"] == []


def test_orphan_cleanup_also_deletes_processed_ogg(therapist, s3_calls):
    artifact = make_artifact(therapist, AudioArtifactStatus.COMPLETED, age_hours=48)
    artifact.processed_key = artifact.object_key.rsplit(".", 1)[0] + ".ogg"
    artifact.save(update_fields=["processed_key"])

    assert _cleanup_orphaned_audio() == 1
    assert set(s3_calls["deleted"]) == {artifact.object_key, artifact.processed_key}


def test_fresh_and_deleted_artifacts_untouched(therapist, s3_calls):
    fresh = make_artifact(therapist, AudioArtifactStatus.UPLOADING, age_hours=1)
    gone = make_artifact(therapist, AudioArtifactStatus.DELETED, age_hours=100)
    assert _cleanup_orphaned_audio() == 0
    fresh.refresh_from_db()
    assert fresh.status == AudioArtifactStatus.UPLOADING
    assert s3_calls["deleted"] == [] and s3_calls["aborted"] == []


def test_storage_error_does_not_block_others(therapist, s3_calls, monkeypatch):
    bad = make_artifact(therapist, AudioArtifactStatus.COMPLETED, age_hours=48)
    good = make_artifact(therapist, AudioArtifactStatus.COMPLETED, age_hours=48)

    def flaky_delete(key):
        if key == bad.object_key:
            raise RuntimeError("s3 недоступен")
        s3_calls["deleted"].append(key)

    monkeypatch.setattr(storage, "delete_object", flaky_delete)
    assert _cleanup_orphaned_audio() == 1
    bad.refresh_from_db()
    good.refresh_from_db()
    assert bad.status == AudioArtifactStatus.COMPLETED  # попробует в следующий час
    assert good.status == AudioArtifactStatus.DELETED
