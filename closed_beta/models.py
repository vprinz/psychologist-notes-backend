from django.db import models


class SessionsPerWeek(models.TextChoices):
    FROM_1_TO_3 = "1_3", "1–3 сессии"
    FROM_4_TO_6 = "4_6", "4–6 сессий"
    FROM_7_TO_10 = "7_10", "7–10 сессий"
    MORE_THAN_10 = "10_plus", "больше 10"


class CurrentNotes(models.TextChoices):
    NOTION = "notion", "Notion"
    GOOGLE_DOCS = "google_docs", "Google Docs"
    TELEGRAM = "telegram", "Telegram"
    PAPER = "paper", "Бумажный блокнот"
    SCATTERED_FILES = "scattered_files", "Разные файлы"
    OTHER = "other", "Другое"


class TestMaterial(models.TextChoices):
    ANONYMIZED = "anonymized", "Да, на обезличенных данных"
    WITH_CONSENT = "with_consent", "С согласием клиента"
    UNSURE = "unsure", "Пока не уверен(а)"


class ApplicationStatus(models.TextChoices):
    NEW = "new", "Новая"
    CONTACTED = "contacted", "Связались"
    INVITED = "invited", "Приглашён(а)"
    DECLINED = "declined", "Отклонена"


class BetaApplication(models.Model):
    """Заявка на закрытый beta-тест с лендинга.

    Лид-данные психолога-кандидата (имя + контакт) — обычные ПД, не спец.
    категория (здоровье клиента). Поэтому без tenant-изоляции и field-шифрования;
    создаётся публичным неаутентифицированным endpoint'ом.
    """

    name = models.CharField("Имя", max_length=200)
    contact = models.CharField("Email или Telegram", max_length=200)
    sessions_per_week = models.CharField(
        "Сессий в неделю", max_length=20, choices=SessionsPerWeek.choices
    )
    current_notes = models.CharField(
        "Как ведёт заметки сейчас", max_length=20, choices=CurrentNotes.choices
    )
    test_material = models.CharField(
        "Готовность к тестовому материалу",
        max_length=20,
        choices=TestMaterial.choices,
    )
    status = models.CharField(
        "Статус обработки",
        max_length=20,
        choices=ApplicationStatus.choices,
        default=ApplicationStatus.NEW,
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]
        verbose_name = "Заявка на beta"
        verbose_name_plural = "Заявки на beta"

    def __str__(self):
        return f"{self.name} ({self.contact})"
