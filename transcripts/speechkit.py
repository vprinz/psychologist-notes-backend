"""SpeechKit v3 async (long audio). При SPEECHKIT_MOCK=true сеть не трогается.

⚠️ Реальная ветка написана по документации API и требует smoke-теста
с живым API-ключом (Фаза 3: «проверка качества на реальной русской речи»).
"""

import json

import requests
from django.conf import settings

STT_URL = "https://stt.api.cloud.yandex.net/stt/v3"
OPERATIONS_URL = "https://operation.api.cloud.yandex.net/operations"

MOCK_TRANSCRIPT = (
    "Это мок-транскрипт сессии для разработки. "
    "Клиент рассказывал о рабочей неделе и сложностях со сном. "
    "Обсуждали упражнение на дыхание из прошлой встречи."
)


def _headers():
    return {"Authorization": f"Api-Key {settings.SPEECHKIT_API_KEY}"}


def submit(audio_url: str) -> str:
    """Ставит распознавание в очередь SpeechKit, возвращает operation id."""
    response = requests.post(
        f"{STT_URL}/recognizeFileAsync",
        headers=_headers(),
        json={
            "uri": audio_url,
            "recognitionModel": {
                "model": "general",
                "audioFormat": {"containerAudio": {"containerAudioType": "OGG_OPUS"}},
            },
        },
        timeout=30,
    )
    response.raise_for_status()
    return response.json()["id"]


def is_done(operation_id: str) -> bool:
    response = requests.get(
        f"{OPERATIONS_URL}/{operation_id}", headers=_headers(), timeout=30
    )
    response.raise_for_status()
    return response.json().get("done", False)


def fetch_result(operation_id: str) -> str:
    """Собирает финальные фрагменты из NDJSON-ответа getRecognition."""
    response = requests.get(
        f"{STT_URL}/getRecognition",
        headers=_headers(),
        params={"operationId": operation_id},
        timeout=60,
    )
    response.raise_for_status()
    chunks = []
    for line in response.text.splitlines():
        if not line.strip():
            continue
        result = json.loads(line).get("result", {})
        final = result.get("final")
        if final and final.get("alternatives"):
            chunks.append(final["alternatives"][0].get("text", ""))
    return " ".join(chunk for chunk in chunks if chunk)
