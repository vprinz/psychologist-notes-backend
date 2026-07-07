"""YandexGPT completion. При YANDEXGPT_MOCK=true сеть не трогается.

⚠️ Реальная ветка написана по документации API и требует smoke-теста
с живым ключом (prompt evaluation — Фаза 4 Architecture §8).

Продуктовые правила CLAUDE.md: только черновики, финальное решение за
специалистом; запрещённые термины (диагноз, лечение, оценка риска,
клиническое заключение) не употребляются ни в промптах, ни в выходах.
"""

import requests
from django.conf import settings

from .models import GenerationType, NoteFormat

COMPLETION_URL = (
    "https://llm.api.cloud.yandex.net/foundationModels/v1/completion"
)

DISCLAIMER = (
    "AI генерирует черновик. Проверьте и отредактируйте. "
    "Финальная интерпретация и решение — за специалистом."
)

_BASE_RULES = (
    "Ты помощник частнопрактикующего психолога. Тебе дают псевдонимизированный "
    "транскрипт сессии (клиент обозначен как [КЛИЕНТ]). Ты готовишь ЧЕРНОВИК, "
    "который специалист проверит и отредактирует; финальное решение — за ним. "
    "Пиши по-русски, опирайся только на содержание транскрипта. "
    "Не ставь диагнозов, не назначай и не упоминай лечение, не оценивай риски, "
    "не делай клинических заключений. Допустимо: рабочие гипотезы, направления "
    "работы, на что обратить внимание."
)

NOTE_FORMAT_INSTRUCTIONS = {
    NoteFormat.FREE: "Составь черновик заметки о сессии в свободной форме.",
    NoteFormat.SOAP: (
        "Составь черновик заметки в формате SOAP: Subjective (что говорил "
        "[КЛИЕНТ]), Objective (наблюдения), Assessment (рабочие гипотезы), "
        "Plan (план работы)."
    ),
    NoteFormat.DAP: (
        "Составь черновик заметки в формате DAP: Data (данные сессии), "
        "Assessment (рабочие гипотезы), Plan (план работы)."
    ),
    NoteFormat.BIRP: (
        "Составь черновик заметки в формате BIRP: Behavior (поведение), "
        "Intervention (интервенции специалиста), Response (отклик [КЛИЕНТ]), "
        "Plan (план работы)."
    ),
    NoteFormat.GIRP: (
        "Составь черновик заметки в формате GIRP: Goal (цель), Intervention "
        "(интервенции), Response (отклик [КЛИЕНТ]), Plan (план работы)."
    ),
}

TYPE_INSTRUCTIONS = {
    GenerationType.SUMMARY: "Составь краткое summary сессии (5-8 предложений).",
    GenerationType.HIGHLIGHTS: (
        "Выдели ключевые моменты сессии списком: значимые темы, цитаты, "
        "повторяющиеся паттерны."
    ),
    GenerationType.DIRECTIONS: (
        "Предложи возможные направления дальнейшей работы списком, "
        "как рабочие гипотезы для специалиста."
    ),
    GenerationType.HOMEWORK: (
        "Предложи черновик домашнего задания для [КЛИЕНТ] по итогам сессии."
    ),
    GenerationType.NEXT_FOCUS: (
        "Сформулируй, на чём может быть фокус следующей сессии и на что "
        "обратить внимание."
    ),
}


def _system_prompt(generation_type: str, note_format: str) -> str:
    if generation_type == GenerationType.NOTE:
        instruction = NOTE_FORMAT_INSTRUCTIONS[NoteFormat(note_format)]
    else:
        instruction = TYPE_INSTRUCTIONS[GenerationType(generation_type)]
    return f"{_BASE_RULES}\n\n{instruction}"


def generate(generation_type: str, note_format: str, pseudonymized_text: str) -> str:
    if settings.YANDEXGPT_MOCK:
        label = f"{generation_type}/{note_format}" if note_format else generation_type
        return (
            f"Мок-черновик ({label}). [КЛИЕНТ] обсуждал сон и рабочую неделю; "
            "продолжить наблюдение за динамикой."
        )

    response = requests.post(
        COMPLETION_URL,
        headers={"Authorization": f"Api-Key {settings.YANDEXGPT_API_KEY}"},
        json={
            "modelUri": f"gpt://{settings.YC_FOLDER_ID}/yandexgpt/latest",
            "completionOptions": {"temperature": 0.3, "maxTokens": "2000"},
            "messages": [
                {"role": "system", "text": _system_prompt(generation_type, note_format)},
                {"role": "user", "text": pseudonymized_text},
            ],
        },
        timeout=120,
    )
    response.raise_for_status()
    return response.json()["result"]["alternatives"][0]["message"]["text"]
