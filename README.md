# Psychologists Platform — Backend

Privacy-first AI-помощник для частнопрактикующих психологов (backend/API).
Django + DRF + procrastinate. Полная архитектура — [docs/Architecture.md](docs/Architecture.md), правила проекта — [CLAUDE.md](CLAUDE.md).

## Запуск через Docker (основной способ)

Нужен только Docker Desktop.

```bash
cp .env.example .env                                  # один раз
docker compose up -d --build
docker compose exec web python manage.py migrate
docker compose exec web python manage.py createsuperuser   # один раз, для админки
```

| Что | Адрес |
|---|---|
| API health | http://localhost:8000/api/health/ |
| Django admin | http://localhost:8000/admin/ |
| MinIO console | http://localhost:9001 (minioadmin / minioadmin) |
| Postgres | localhost:**5433** (app / app / app) — 5433, чтобы не конфликтовать с хостовым Postgres |

Код примонтирован в контейнеры, gunicorn запущен с `--reload` — правки подхватываются
без перезапуска. Пересборка (`--build`) нужна только при изменении зависимостей.

```bash
docker compose logs -f web      # логи API
docker compose logs -f worker   # логи фоновых задач
docker compose down             # остановить (данные сохраняются)
docker compose down -v          # остановить и стереть данные БД/MinIO
```

## Гибридный запуск (Django на хосте, для IDE/отладчика)

Инфраструктура в docker, Django — локально через [uv](https://docs.astral.sh/uv/)
(`brew install uv`).

```bash
cp .env.local.example .env.local        # один раз; отличие от .env — хосты localhost
uv sync                                 # один раз; создаёт .venv
docker compose up -d db minio createbuckets
uv run --env-file .env.local python manage.py runserver
```

Worker при необходимости — вторым процессом:

```bash
uv run --env-file .env.local python manage.py procrastinate worker
```

БД и MinIO общие для обоих способов запуска: миграции и данные видны и там, и там.
Не запускайте докерный `web` и локальный `runserver` одновременно — оба хотят порт 8000.

**PyCharm:** interpreter — `.venv` из корня проекта; в run configuration подключите
переменные из `.env.local` (плагин EnvFile или вручную).

## Тесты

```bash
uv run --env-file .env.local pytest     # локально
docker compose exec web pytest          # или в контейнере
```
