from types import SimpleNamespace

from core.privacy import pseudonymize


def make_client(display_name="", contact=""):
    return SimpleNamespace(display_name=display_name, contact=contact)


def test_replaces_full_name_and_tokens():
    client = make_client("Анна Каренина", "+7 900 123-45-67")
    text = "Анна Каренина опоздала. Анна говорила про сон. Тел: +7 900 123-45-67."
    result = pseudonymize(text, client)
    assert "Анна" not in result
    assert "Каренина" not in result
    assert "+7 900 123-45-67" not in result
    assert "[КЛИЕНТ]" in result


def test_short_tokens_not_replaced_globally():
    client = make_client("Анна К.")
    result = pseudonymize("Анна К. пришла. Кофе не пила.", client)
    # Полное имя заменено, но инициал «К.» не тронул слово «Кофе»
    assert result.startswith("[КЛИЕНТ] пришла.")
    assert "Кофе" in result


def test_empty_contact_is_skipped():
    client = make_client("Анна", "")
    assert pseudonymize("Анна была", client) == "[КЛИЕНТ] была"


def test_text_without_pii_untouched():
    client = make_client("Анна", "@anna")
    text = "Обсуждали дыхательные упражнения."
    assert pseudonymize(text, client) == text
