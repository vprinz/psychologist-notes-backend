"""Перепаковка аудио перед SpeechKit.

MediaRecorder в браузере пишет webm/opus, а SpeechKit принимает контейнеры
OGG_OPUS/MP3/WAV, но не webm. Перепаковываем webm→ogg на воркере: `-c:a copy`
меняет только контейнер, кодек Opus не перекодируется — без потери качества
и почти без нагрузки.
"""

import os
import subprocess
import tempfile

from core import storage


def remux_webm_to_ogg(src_key: str, dst_key: str):
    with tempfile.TemporaryDirectory() as tmp:
        src = os.path.join(tmp, "in.webm")
        dst = os.path.join(tmp, "out.ogg")
        storage.download_to_file(src_key, src)
        subprocess.run(
            ["ffmpeg", "-y", "-i", src, "-c:a", "copy", dst],
            check=True,
            capture_output=True,
        )
        storage.upload_file(dst, dst_key, content_type="audio/ogg")
