# API — контракт для фронта

Единственный источник истины по HTTP-контракту backend'а. Меняешь endpoint —
меняешь этот файл в том же коммите. Frontend-репа ссылается сюда из своего CLAUDE.md.

Базовый URL: из окружения фронта (`NEXT_PUBLIC_API_URL`); dev — `http://localhost:8000`.

## Локальный запуск backend (для разработки фронта)

```bash
cp .env.example .env
docker compose up -d --build
docker compose exec web python manage.py migrate
docker compose exec web python manage.py createsuperuser   # аккаунт психолога
```

CORS для `http://localhost:3000` разрешён из коробки. AI в dev замокан
(`AI_MOCK=true`, общий рубильник для SpeechKit и YandexGPT): пайплайн проходит
целиком, транскрипт и черновики — фиксированные мок-тексты, `ready` наступает за
секунды. Ветки можно включать по отдельности через `SPEECHKIT_MOCK` / `YANDEXGPT_MOCK`,
но для фронта это прозрачно — контракт ответов одинаковый.

## Аутентификация: session cookie + CSRF (не JWT)

- Все запросы — `fetch(..., { credentials: "include" })`, без исключений.
- Перед логином: `GET /api/auth/csrf/` — ставит cookie `csrftoken` (не httpOnly, читается JS).
- Все небезопасные методы (POST/PATCH/PUT/DELETE) — с заголовком
  `X-CSRFToken: <значение cookie csrftoken>`.
- **Неавторизованный запрос → 403, не 401.** Отличать от 403 гейта согласия по `detail`
  (см. «Гейт согласия» ниже).
- Сессия — в httpOnly cookie; никаких токенов в localStorage.

| Метод и путь | Тело | Ответ |
|---|---|---|
| `GET /api/auth/csrf/` | — | ставит `csrftoken` |
| `POST /api/auth/login/` | `{email, password}` | `{id, email}`; 400 неверная пара; 429 троттлинг (10/мин) |
| `POST /api/auth/logout/` | — | 204 |
| `GET /api/auth/me/` | — | `{id, email}` |

## Клиенты

| Метод и путь | Тело | Ответ |
|---|---|---|
| `GET /api/clients/` | — | список `{id, display_name, contact, created_at}` |
| `POST /api/clients/` | `{display_name, contact?}` | 201 |
| `GET/PATCH/DELETE /api/clients/{id}/` | — | стандартный CRUD |

Tenant-изоляция везде: чужая сущность (другого психолога) — всегда **404**, не 403.

## Сессии

| Метод и путь | Тело | Ответ |
|---|---|---|
| `POST /api/sessions/` | `{client, format?}` | 201 `{id, client, format, status, started_at}`; `status` всегда `recording` |
| `GET /api/sessions/?client=N` | — | история (без `?client` — все сессии психолога) |
| `GET /api/sessions/{id}/` | — | деталь |

`format`: `online` (default) \| `in_person`.

**Статусы** (конечный автомат, через API не меняются):
`recording → uploading → transcribing → generating → ready`; из любого рабочего — `failed`.
После успешного finalize фронт поллит `GET /api/sessions/{id}/` (интервал ~3-5с) до
`ready`/`failed`. `ready` = транскрипт и оба черновика (`note` + `homework`) доступны.

## Запись: presigned multipart upload

| Метод и путь | Тело | Ответ |
|---|---|---|
| `POST /api/sessions/{id}/recording/start/` | — | 200 `{status}`; 409 сессия не в `recording`; 403 нет согласия |
| `POST /api/sessions/{id}/recording/parts/` | `{part_numbers: [1,2,...]}` (≤1000) | `{urls: {"1": presignedUrl, ...}}`; 409 загрузка не начата/завершена |
| `POST /api/sessions/{id}/recording/finalize/` | `{parts_count: M}` | 200 = собрано, пайплайн запущен; 400 `{missing_parts: [...]}`; 409 повторный finalize; 403 нет согласия (нужны все 3 scope) |

Контракт uploader'а:

- Каждый парт грузится браузером `PUT`-запросом бинаря по своему presigned URL
  **напрямую в Object Storage** — через backend аудио не проксируется.
- **Парт ≥5 МБ (кроме последнего)** — требование S3 multipart. Чанки MediaRecorder
  (~7с, десятки КБ) агрегируются в парты на клиенте. Чанк ≠ парт.
- Номера партов — `1..M` без дырок. `parts_count` в finalize — число **партов**.
- `recording/start` **идемпотентен**: recovery после перезагрузки вызывает его снова
  и продолжает тот же upload.
- 400 с `missing_parts` — штатный recovery-сценарий: догрузить перечисленное и
  повторить finalize.
- Presigned URL живёт 1 час; протухший URL → перезапросить через `recording/parts/`.

## Транскрипт

| Метод и путь | Ответ |
|---|---|
| `GET /api/sessions/{id}/transcript/` | `{id, session, text, created_at, delete_after}`; 404 — ещё нет или удалён |
| `DELETE /api/sessions/{id}/transcript/` | 204; необратимо (текст стирается) |

`delete_after` — срок авто-удаления (TTL-уборщик backend'а); показывать в UI.

## Черновики (generations)

| Метод и путь | Тело | Ответ |
|---|---|---|
| `GET /api/generations/?session=N` | — | список (2 шт. при `ready`: `note` + `homework`) |
| `GET /api/generations/{id}/` | — | деталь |
| `PATCH /api/generations/{id}/` | `{edited_text}` | правка; `status: draft→edited` |

Объект: `{id, session, type, ai_draft, edited_text, status, created_at, disclaimer}`.

- `type`: `note` \| `homework`. Больше форматов заметки нет — заметка всегда DAP.
- **`note`**: `ai_draft` и `edited_text` — объект секций
  `{risk, data, assessment, plan}` (все значения — строки):
  - `risk` — блок риска: прямые цитаты, либо «Признаков риска в данной сессии не зафиксировано»;
  - `data` — D (Данные), `assessment` — A (Оценка), `plan` — P (План работы, **без домашнего задания**).
- **`homework`**: `ai_draft` и `edited_text` — строка (домашнее задание отдельным блоком).
- `edited_text` пуст (`""`), пока специалист не правил. PATCH шлёт ту же форму, что у `ai_draft` соответствующего `type` (объект для `note`, строка для `homework`).
- `ai_draft` неизменяем (PATCH его игнорирует); правка живёт в `edited_text` отдельно.
- `disclaimer` приходит с каждым объектом — рендерить рядом с каждым выходом, не хардкодить.

## Согласия

| Метод и путь | Тело | Ответ |
|---|---|---|
| `POST /api/consents/` | `{client, scopes?}` | 201 `{sign_token, token_expires_at, consents: [...]}` |
| `GET /api/consents/?client=N` | — | список `{id, client, scope, signed_at, revoked_at, ...}` |
| `POST /api/consents/{id}/revoke/` | — | отзыв; гейт закрывается мгновенно |
| `GET /api/public/consents/{token}/` | **без auth** | `{scopes, consent_text_version}`; 404 нет/подписан; 410 истёк |
| `POST /api/public/consents/{token}/sign/` | **без auth** | `{signed_scopes}` — подписывает все scope токена разом |

- `scopes` (default все три): `recording`, `ai_processing`, `transcript_storage`.
- Magic-link ведёт на **страницу фронта** (например `/consent/[token]`), она дергает
  public-endpoint'ы. В public-ответах нет имён — текст согласия рендерит фронт.
- Токен одноразовый (после подписи — 404) и живёт 7 дней (после — 410).

### Гейт согласия

Recording-endpoint'ы без активного согласия возвращают **403** с `detail`,
начинающимся с «Нет активного согласия» — по этому признаку UI показывает CTA
«Отправить клиенту ссылку на согласие», а не редирект на логин.

## Beta-заявки (публичный лендинг)

Форма «Заявка на beta» на маркетинговом лендинге. Endpoint **публичный, без auth
и без CSRF-токена** (как public-consent'ы) и **троттлится по IP — 10/час**.
Лендинг живёт на отдельном домене — его origin нужно добавить в
`CORS_ALLOWED_ORIGINS` окружения, иначе браузерный POST заблокирует CORS.

| Метод и путь | Тело | Ответ |
|---|---|---|
| `POST /api/public/beta-applications/` | см. ниже | 201 `{id, status, created_at}`; 400 невалидное тело / неизвестный enum; 429 троттлинг |

Тело (**все поля обязательны**):

```json
{
  "name": "Анна",
  "contact": "you@mail.com или @username",
  "sessions_per_week": "4_6",
  "current_notes": "notion",
  "test_material": "anonymized"
}
```

Значения select'ов — фиксированные enum-ключи (фронт шлёт ключ, не подпись):

- `sessions_per_week`: `1_3` (1–3 сессии) \| `4_6` (4–6 сессий) \| `7_10` (7–10 сессий) \| `10_plus` (больше 10).
- `current_notes`: `notion` \| `google_docs` \| `telegram` \| `paper` (Бумажный блокнот) \| `scattered_files` (Разные файлы) \| `other` (Другое).
- `test_material`: `anonymized` (на обезличенных данных) \| `with_consent` (с согласием клиента) \| `unsure` (пока не уверен).

- Неизвестный ключ или пустое поле → **400**. ПД (`name`/`contact`) в ответе не эхоятся.
- `status` в ответе всегда `new` (дальнейшая обработка — в Django admin).
- Скрытое honeypot-поле `website` (анти-спам): если прислать непустым — ответ 201, но заявка не сохраняется. Реальная форма его не заполняет.

## Сводка кодов ошибок

| Код | Значение |
|---|---|
| 400 | невалидное тело; у finalize — `missing_parts` |
| 403 | не залогинен **или** нет согласия (различать по `detail`) |
| 404 | нет сущности / чужая сущность / использованный magic-link |
| 409 | конфликт состояния (повторный finalize, старт вне `recording`) |
| 410 | просроченный magic-link |
| 429 | троттлинг (логин 10/мин; beta-заявки 10/час) |
