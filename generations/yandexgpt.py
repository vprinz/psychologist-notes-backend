"""YandexGPT completion. При YANDEXGPT_MOCK=true сеть не трогается.

⚠ Реальная ветка написана по документации API и требует smoke-теста
с живым ключом (prompt evaluation — Фаза 4 Architecture §8).

Продуктовые правила CLAUDE.md: только черновики, финальное решение за
специалистом; запрещённые термины (диагноз, лечение, оценка риска,
клиническое заключение) не употребляются ни в промптах, ни в выходах.

Заметка отдаётся единственным форматом DAP. Модель возвращает JSON-объект
секций {risk, data, assessment, plan}; домашнее задание — обычный текст.
"""

import json

import requests
from django.conf import settings

from .models import GenerationType

COMPLETION_URL = (
    "https://llm.api.cloud.yandex.net/foundationModels/v1/completion"
)

DISCLAIMER = (
    "AI генерирует черновик. Проверьте и отредактируйте. "
    "Финальная интерпретация и решение — за специалистом."
)

# Плейсхолдеры-заглушки: единый текст для промпта, мока и fallback-разбора
NO_RISK = "Признаков риска в данной сессии не зафиксировано"
ASSESSMENT_BY_THERAPIST = "[Заполняется терапевтом]"
NO_PLAN = "План на следующую сессию не обсуждался"
NO_HOMEWORK = "Домашнее задание в этой сессии не обсуждалось"

NOTE_SECTIONS = ("risk", "data", "assessment", "plan")

_BASE_RULES = (
    "Ты — ассистент частнопрактикующего психолога. Ты готовишь черновик "
    "заметки о сессии на основе псевдонимизированного транскрипта (клиент "
    "обозначен как [КЛИЕНТ]); специалист его проверит и отредактирует, "
    "финальное решение — за ним.\n\n"
    "Жёсткие правила:\n"
    "1. Ты только извлекаешь и структурируешь то, что реально прозвучало в "
    "транскрипте. Ты не ставишь диагнозов, не назначаешь и не упоминаешь "
    "лечение, не оцениваешь риски, не делаешь клинических заключений, не "
    "придумываешь гипотезы, которых не было в разговоре.\n"
    "2. Значения полей пиши обычным текстом, без markdown-разметки (без "
    "звёздочек, решёток, оформленных списков).\n"
    "3. Пиши строго на русском языке, даже если транскрипт на другом языке.\n"
    "4. Клиента называй [КЛИЕНТ] — имя не подставляй.\n"
    "5. Если по разделу мало информации — не растягивай и не придумывай, "
    "напиши коротко и честно."
)

_NOTE_INSTRUCTION = (
    "Составь черновик заметки о сессии в формате DAP. Верни строго "
    'JSON-объект с ключами "risk", "data", "assessment", "plan" и '
    "текстовыми значениями, без каких-либо пояснений вне JSON.\n\n"
    'risk: если в транскрипте есть любые упоминания суицидальных мыслей, '
    "самоповреждения, употребления веществ с целью навредить себе — приведи "
    "их здесь полными прямыми цитатами [КЛИЕНТ], не пересказывай своими "
    f'словами. Если таких упоминаний нет — напиши ровно "{NO_RISK}".\n\n'
    "data (Данные): всё, что происходило на сессии, в хронологическом "
    "порядке — с чем пришёл [КЛИЕНТ], что говорил о себе (близко к его словам, "
    "с прямыми цитатами там, где важно), что наблюдалось (поведение, эмоции, "
    "изменения по ходу), ключевые темы и повороты разговора.\n\n"
    "assessment (Оценка): только то, что реально прозвучало и значимо "
    "профессионально — паттерны, которые назвал сам специалист; явно "
    "прозвучавшие связи с прошлыми темами; заметные изменения состояния "
    "[КЛИЕНТ]. Не добавляй гипотез или заключений, которых не было в "
    f'разговоре. Если ничего такого явно не прозвучало — напиши ровно '
    f'"{ASSESSMENT_BY_THERAPIST}".\n\n'
    "plan (План работы): только то, что специалист и [КЛИЕНТ] явно обсудили и "
    "о чём договорились относительно следующей сессии. Домашнее задание сюда "
    "не включай. Ничего от себя не добавляй. Если явных договорённостей не "
    f'было — напиши ровно "{NO_PLAN}".'
)

_HOMEWORK_INSTRUCTION = (
    "Извлеки домашнее задание, о котором [КЛИЕНТ] и специалист явно "
    "договорились в транскрипте: что именно [КЛИЕНТ] собирается делать между "
    "сессиями. Приведи близко к тому, как это прозвучало, без своих "
    "добавлений, техник и рекомендаций. Верни обычный текст. Если домашнее "
    f'задание в этой сессии явно не обсуждалось — напиши ровно "{NO_HOMEWORK}".'
)

_INSTRUCTIONS = {
    GenerationType.NOTE: _NOTE_INSTRUCTION,
    GenerationType.HOMEWORK: _HOMEWORK_INSTRUCTION,
}


def _system_prompt(generation_type: str) -> str:
    return f"{_BASE_RULES}\n\n{_INSTRUCTIONS[GenerationType(generation_type)]}"


def _mock(generation_type: str) -> str:
    if generation_type == GenerationType.NOTE:
        return json.dumps(
            {
                "risk": NO_RISK,
                "data": "Мок-данные: [КЛИЕНТ] говорил про сон и рабочую неделю.",
                "assessment": ASSESSMENT_BY_THERAPIST,
                "plan": NO_PLAN,
            },
            ensure_ascii=False,
        )
    return NO_HOMEWORK


def _normalize_note(raw: str) -> str:
    """Ответ модели → канонический JSON-объект секций DAP.

    Терпимо к обёрткам ```json и лишнему тексту; при неудаче кладёт весь ответ
    в data, а остальные секции — в заглушки, чтобы черновик не терялся."""
    text = raw.strip()
    if text.startswith("```"):
        text = text.split("```", 2)[1]
        if text.startswith("json"):
            text = text[len("json"):]
    start, end = text.find("{"), text.rfind("}")
    parsed = None
    if start != -1 and end != -1:
        try:
            parsed = json.loads(text[start : end + 1])
        except ValueError:
            parsed = None

    if not isinstance(parsed, dict):
        parsed = {"data": raw.strip()}
    sections = {
        "risk": parsed.get("risk") or NO_RISK,
        "data": parsed.get("data") or "",
        "assessment": parsed.get("assessment") or ASSESSMENT_BY_THERAPIST,
        "plan": parsed.get("plan") or NO_PLAN,
    }
    return json.dumps(sections, ensure_ascii=False)


def _complete(system_text: str, user_text: str) -> str:
    response = requests.post(
        COMPLETION_URL,
        headers={"Authorization": f"Api-Key {settings.YANDEXGPT_API_KEY}"},
        json={
            "modelUri": f"gpt://{settings.YC_FOLDER_ID}/yandexgpt/latest",
            "completionOptions": {"temperature": 0.2, "maxTokens": "2000"},
            "messages": [
                {"role": "system", "text": system_text},
                {"role": "user", "text": user_text},
            ],
        },
        timeout=120,
    )
    response.raise_for_status()
    return response.json()["result"]["alternatives"][0]["message"]["text"]


def generate(generation_type: str, pseudonymized_text: str) -> str:
    """Возвращает строку для хранения в ai_draft: JSON-секции для note,
    обычный текст для homework."""
    if settings.YANDEXGPT_MOCK:
        return _mock(generation_type)

    raw = _complete(_system_prompt(generation_type), pseudonymized_text)
    if generation_type == GenerationType.NOTE:
        return _normalize_note(raw)
    return raw.strip()
