"""Псевдонимизация перед внешним AI (CLAUDE.md): в YandexGPT уходит только
текст, имя/контакты клиента → [КЛИЕНТ]. Идентификаторы не отправляются."""

PLACEHOLDER = "[КЛИЕНТ]"

# Токены короче не заменяем: инициал «К.» стёр бы половину текста
MIN_TOKEN_LENGTH = 3


def pseudonymize(text: str, client) -> str:
    values = []
    for value in (client.display_name, client.contact):
        value = (value or "").strip()
        if not value:
            continue
        values.append(value)
        values += [t for t in value.split() if len(t) >= MIN_TOKEN_LENGTH]

    # Сначала длинные, чтобы «Анна Каренина» не превратилась в «[КЛИЕНТ] Каренина»
    for value in sorted(set(values), key=len, reverse=True):
        text = text.replace(value, PLACEHOLDER)
    return text
