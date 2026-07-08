# Деплой nonprod

Одна Compute VM в `ru-central1` с docker-compose: `web` (gunicorn) + `worker`
(procrastinate) + `db` (Postgres) + `caddy` (авто-TLS, reverse proxy на `api.*`).
Образ бэкенда собирается в GitHub Actions и едет через Yandex Container Registry.
Данные — синтетика, field-шифрование выключено.

Деплой автоматический: пуш в `main` → сборка образа → push в YCR → SSH на VM →
`migrate` → `up -d` (см. `.github/workflows/deploy-nonprod.yml`).

---

## Твои шаги (провижининг — один раз)

### 1. Домен
Нужен один поддомен под API (напр. `api.nonprod.<домен>`).
1. Купи домен у регистратора. Для РФ-проекта проще всего **reg.ru** (оплата в
   рублях, `.ru` ~200–800 ₽/год, есть и `.com`); альтернативы — nic.ru,
   Cloudflare/Namecheap для generic-TLD.
2. Поиск свободного имени → оформи заказ → оплати. Домен активируется за минуты–часы.
3. DNS-запись добавишь **после** создания VM (шаг 2), когда будет её IP.

### 2. Compute VM
1. Консоль YC → **Compute Cloud** → *Создать ВМ*.
2. Образ — Ubuntu 22.04/24.04 LTS; 2 vCPU / 2–4 ГБ RAM хватит для nonprod;
   диск 20–30 ГБ SSD.
3. Публичный IP — **включи** (нужен для домена и Let's Encrypt).
4. SSH-ключ — добавь свой публичный ключ (логин, напр. `ubuntu`).
5. После создания скопируй **публичный IP**.
6. Зайди по SSH и поставь Docker:
   ```bash
   curl -fsSL https://get.docker.com | sh
   sudo usermod -aG docker $USER   # перелогинься после этого
   sudo mkdir -p /opt/psy-notes-backend && sudo chown $USER /opt/psy-notes-backend
   ```
7. Firewall/Security Group: открой входящие **22, 80, 443**.

### 3. DNS на VM
У регистратора (шаг 1) создай **A-запись**: host `api.nonprod` (или твой поддомен)
→ публичный IP VM. Проверка: `dig +short api.nonprod.<домен>` вернёт IP.

### 4. Object Storage (отдельный nonprod-бакет)
Architecture §7 — свой бакет на окружение. В каталоге nonprod (или в `psy-notes-dev`,
если решишь переиспользовать SA):
1. Создай бакет `psy-notes-nonprod-audio` (приватный, `ru-central1`).
2. Сервис-аккаунт с ролями `storage.editor`, `ai.speechkit-stt.user`,
   `ai.languageModels.user`; выпусти статический ключ (S3) и API-ключ (AI).
3. CORS на бакете (после того как узнаешь origin фронта nonprod):
   `manage.py set_bucket_cors` с нужным `CORS_ALLOWED_ORIGINS`, либо позже.

### 5. Container Registry + сервис-аккаунт для CI
1. Консоль YC → **Container Registry** → создать реестр. Скопируй **Registry ID**.
2. Сервис-аккаунт `ci-pusher` с ролью `container-registry.images.pusher`.
3. Создай ему **авторизованный ключ** (JSON) — понадобится в GitHub secrets.

### 6. .env на VM
Скопируй `deploy/.env.nonprod.example` → `/opt/psy-notes-backend/.env` и заполни:
образ (`cr.yandex/<registry-id>/psy-notes-backend:latest`), `API_DOMAIN`,
`DJANGO_SECRET_KEY`, пароль Postgres, S3-креды nonprod-бакета, AI-ключи,
`YC_FOLDER_ID`. Этот файл живёт только на VM (секреты, не в репо).

### 7. GitHub Secrets (репозиторий бэкенда → Settings → Secrets → Actions)
- `YC_CR_JSON_KEY` — содержимое JSON-ключа `ci-pusher` (шаг 5.3)
- `YC_REGISTRY_ID` — Registry ID (шаг 5.1)
- `SSH_HOST` — публичный IP VM
- `SSH_USER` — логин на VM (напр. `ubuntu`)
- `SSH_KEY` — приватный SSH-ключ к VM

### 8. Первый деплой
После шагов 1–7 — пуш в `main` (или запусти workflow «Deploy nonprod» вручную).
Actions соберёт образ, зальёт в YCR, задеплоит на VM и прогонит миграции. Caddy
выпустит TLS-сертификат при первом обращении к `https://api.nonprod.<домен>`.

Проверка: `https://api.nonprod.<домен>/api/health/` → `{"status":"ok"}`.

---

## Что уже сделано в репе
- `Dockerfile` — прод-образ (collectstatic вшит, ffmpeg для ремукса).
- `deploy/docker-compose.nonprod.yml`, `deploy/Caddyfile` — стек VM.
- `deploy/.env.nonprod.example` — шаблон окружения.
- `.github/workflows/deploy-nonprod.yml` — CI/CD.

## Дальнейшие ручные действия
- Суперюзер для админки: `docker compose -f docker-compose.nonprod.yml run --rm web python manage.py createsuperuser` на VM.
- Логи: `docker compose -f docker-compose.nonprod.yml logs -f web worker`.
