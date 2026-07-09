import os
from pathlib import Path

import dj_database_url

BASE_DIR = Path(__file__).resolve().parent.parent.parent

SECRET_KEY = os.environ["DJANGO_SECRET_KEY"]

DEBUG = os.environ.get("DJANGO_DEBUG", "false").lower() == "true"

ALLOWED_HOSTS = [
    h.strip()
    for h in os.environ.get("DJANGO_ALLOWED_HOSTS", "").split(",")
    if h.strip()
]

INSTALLED_APPS = [
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    "rest_framework",
    "corsheaders",
    "procrastinate.contrib.django",
    "core",
    "accounts",
    "clients",
    "therapy_sessions",
    "transcripts",
    "generations",
    "consents",
    "audit",
    "closed_beta",
]

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "whitenoise.middleware.WhiteNoiseMiddleware",
    "corsheaders.middleware.CorsMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]

ROOT_URLCONF = "config.urls"

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
            ],
        },
    },
]

WSGI_APPLICATION = "config.wsgi.application"

DATABASES = {
    "default": dj_database_url.config(conn_max_age=60),
}

AUTH_USER_MODEL = "accounts.Therapist"

AUTH_PASSWORD_VALIDATORS = [
    {"NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator"},
    {"NAME": "django.contrib.auth.password_validation.MinimumLengthValidator"},
    {"NAME": "django.contrib.auth.password_validation.CommonPasswordValidator"},
    {"NAME": "django.contrib.auth.password_validation.NumericPasswordValidator"},
]

REST_FRAMEWORK = {
    # Безопасный дефолт: всё закрыто, публичные endpoint'ы открываются явно
    "DEFAULT_PERMISSION_CLASSES": ["rest_framework.permissions.IsAuthenticated"],
    "DEFAULT_AUTHENTICATION_CLASSES": [
        "rest_framework.authentication.SessionAuthentication",
    ],
    "DEFAULT_THROTTLE_RATES": {
        "login": "10/min",
        # Публичная форма заявок на beta с лендинга — анти-спам по IP.
        # Лендинг живёт на отдельном домене (app.*/marketing) — его origin
        # нужно добавить в CORS_ALLOWED_ORIGINS (env), т.к. форма POST'ит кросс-доменно.
        "beta": "10/hour",
    },
}

CORS_ALLOWED_ORIGINS = [
    o.strip()
    for o in os.environ.get("CORS_ALLOWED_ORIGINS", "").split(",")
    if o.strip()
]
CORS_ALLOW_CREDENTIALS = True
CSRF_TRUSTED_ORIGINS = CORS_ALLOWED_ORIGINS

LANGUAGE_CODE = "ru-ru"
TIME_ZONE = "Europe/Moscow"
USE_I18N = True
USE_TZ = True

FIELD_ENCRYPTION_ENABLED = (
    os.environ.get("FIELD_ENCRYPTION_ENABLED", "false").lower() == "true"
)

# S3-совместимое хранилище: MinIO в dev, Yandex Object Storage в облаке.
# Публичный эндпоинт подписывается в presigned URL для браузера;
# в облаке оба эндпоинта совпадают.
S3_ENDPOINT_URL = os.environ.get("S3_ENDPOINT_URL", "")
S3_PUBLIC_ENDPOINT_URL = os.environ.get("S3_PUBLIC_ENDPOINT_URL", S3_ENDPOINT_URL)
S3_BUCKET = os.environ.get("S3_BUCKET", "")
S3_ACCESS_KEY = os.environ.get("S3_ACCESS_KEY", "")
S3_SECRET_KEY = os.environ.get("S3_SECRET_KEY", "")
S3_REGION = os.environ.get("S3_REGION", "ru-central1")
S3_PRESIGN_EXPIRY_SECONDS = 3600

# AI: в dev/тестах моки, реальные вызовы — только с ключами (CLAUDE.md).
# AI_MOCK — общий рубильник; SPEECHKIT_MOCK/YANDEXGPT_MOCK его переопределяют
# по отдельности, чтобы тестировать распознавание и генерацию независимо
# (SpeechKit требует достижимого хранилища, YandexGPT — нет).
AI_MOCK = os.environ.get("AI_MOCK", "true").lower() == "true"
SPEECHKIT_MOCK = os.environ.get("SPEECHKIT_MOCK", str(AI_MOCK)).lower() == "true"
YANDEXGPT_MOCK = os.environ.get("YANDEXGPT_MOCK", str(AI_MOCK)).lower() == "true"
SPEECHKIT_API_KEY = os.environ.get("SPEECHKIT_API_KEY", "")
YANDEXGPT_API_KEY = os.environ.get("YANDEXGPT_API_KEY", "")
YC_FOLDER_ID = os.environ.get("YC_FOLDER_ID", "")

# Хранение транскриптов: по умолчанию + авто-TTL (Architecture §3)
TRANSCRIPT_TTL_DAYS = int(os.environ.get("TRANSCRIPT_TTL_DAYS", "90"))

# Согласия: версия текста фиксируется в каждой подписи (⚖️ текст — на юристе)
CONSENT_TEXT_VERSION = os.environ.get("CONSENT_TEXT_VERSION", "draft-2026-07")
CONSENT_TOKEN_TTL_DAYS = int(os.environ.get("CONSENT_TOKEN_TTL_DAYS", "7"))

# Audit log обязателен в prod; в dev включён, чтобы вести себя одинаково
AUDIT_LOG_ENABLED = os.environ.get("AUDIT_LOG_ENABLED", "true").lower() == "true"

# Осиротевшее аудио (finalize не случился / пайплайн упал) убирается уборщиком
AUDIO_ORPHAN_MAX_AGE_HOURS = int(os.environ.get("AUDIO_ORPHAN_MAX_AGE_HOURS", "24"))

STATIC_URL = "static/"
STATIC_ROOT = BASE_DIR / "staticfiles"

DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"
