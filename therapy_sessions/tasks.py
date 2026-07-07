"""Уборка осиротевшего аудио — вторая страховка transient-инварианта:
основное удаление происходит сразу после транскрибации, но брошенные
записи (finalize не случился, пайплайн упал) тоже не должны жить вечно."""

import datetime
import logging

from django.conf import settings
from django.utils import timezone
from procrastinate.contrib.django import app

from core import storage

from .models import AudioArtifact, AudioArtifactStatus

logger = logging.getLogger(__name__)


@app.periodic(cron="30 * * * *")
@app.task(name="therapy_sessions.cleanup_orphaned_audio")
def cleanup_orphaned_audio(timestamp: int):
    _cleanup_orphaned_audio()


def _cleanup_orphaned_audio() -> int:
    cutoff = timezone.now() - datetime.timedelta(
        hours=settings.AUDIO_ORPHAN_MAX_AGE_HOURS
    )
    orphans = AudioArtifact.objects.exclude(
        status=AudioArtifactStatus.DELETED
    ).filter(created_at__lt=cutoff)

    count = 0
    for artifact in orphans:
        try:
            if artifact.status == AudioArtifactStatus.UPLOADING:
                # Незавершённый multipart: парты копятся невидимо, abort чистит их
                storage.abort_multipart_upload(
                    artifact.object_key, artifact.multipart_id
                )
            else:
                storage.delete_object(artifact.object_key)
            if artifact.processed_key:
                # Перепакованный ogg мог остаться, если пайплайн упал после ремукса
                storage.delete_object(artifact.processed_key)
        except Exception:
            logger.exception("Не удалось убрать аудио артефакта %s", artifact.id)
            continue
        artifact.status = AudioArtifactStatus.DELETED
        artifact.deleted_at = timezone.now()
        artifact.save(update_fields=["status", "deleted_at"])
        count += 1
    return count
