# Архитектура MVP — Psychologists Platform (Yandex Cloud)

> Статус: рабочий документ для имплементации в Claude Code.
> Стек: **Django + DRF (backend) / Next.js (frontend) / SpeechKit + YandexGPT (AI)**, всё в Yandex Cloud (ru-central1).
> Оператор ПД — компания владельца (самозанятый). Данные клиента = **специальная категория ПД (здоровье)**.
> Это не юридическое заключение. Пункты ⚖️ — на проверку юристу.

---

## 0. Главный технический риск — записать первым

Единственный по-настоящему трудный узел — **запись аудио, которая не теряется** при переключении вкладок, потере интернета, перезагрузке и сворачивании. Всё остальное (CRUD, AI-вызовы, заметки) стандартно. **Порядок реализации перевёрнут: запись делается и стресс-тестируется рано (Фаза 2), до AI.**

Смена backend с Node на Django **этот узел не меняет**: запись — целиком клиентский JavaScript, backend только выдаёт presigned-ссылку и финализирует загрузку.

### Честное ограничение (продуктовое решение, не баг)
Браузерный `MediaRecorder` на **десктопе** при переключении вкладок продолжает писать. На **мобильном** при сворачивании браузера ОС (особенно iOS) может приостановить JS и микрофон — ограничение платформы, на web не обходится.
MVP-решение: **local-first + честный UX** — пишем чанками в IndexedDB, ничего не теряем при сети/вкладках/перезагрузке; на мобильном просим не сворачивать приложение (Wake Lock + предупреждение). Нативная обёртка — вне scope MVP.

---

## 1. Схема компонентов

```mermaid
flowchart TD
    subgraph Client["Браузер / телефон (психолог) — Next.js"]
      Rec["Запись: MediaRecorder<br/>чанки ~7с"]
      IDB[("IndexedDB<br/>локальный буфер")]
      Up["Uploader<br/>retry + backoff"]
      Rec --> IDB --> Up
    end

    subgraph YC["Yandex Cloud — ru-central1"]
      API["Backend: Django + DRF<br/>gunicorn"]
      WRK["Worker: procrastinate<br/>(Postgres-очередь)"]
      PG[("Managed PostgreSQL<br/>+ field-encryption (prod)")]
      OS[("Object Storage<br/>аудио, TRANSIENT")]
      KMS["KMS — ключи (prod)"]
      LB["Lockbox — секреты"]
    end

    subgraph AI["AI-сервисы РФ (Yandex)"]
      SK["SpeechKit v3<br/>async (long audio)"]
      GPT["YandexGPT<br/>генерация черновиков"]
    end

    ClientPortal["Кабинет клиента<br/>magic-link, только согласие"]

    Up -- "presigned multipart upload" --> OS
    Client -- "REST / auth" --> API
    API --- PG
    WRK --- PG
    API --- LB
    API -- "envelope encrypt (prod)" --> KMS
    API -- "ставит задачи в очередь (PG)" --> WRK
    WRK -- "читает аудио" --> OS
    WRK -- "транскрибация" --> SK
    WRK -- "после транскрипта: УДАЛИТЬ аудио" --> OS
    WRK -- "псевдонимизир. текст" --> GPT
    ClientPortal --> API
```

---

## 2. Аудио-пайплайн (критический узел)

**Запись (клиент, Next.js):**
1. `getUserMedia` → `MediaRecorder` с `timeslice ≈ 7000мс` → чанки (webm/opus).
2. Каждый чанк **сразу** пишется в **IndexedDB** с порядковым номером — страховочная сетка, переживает перезагрузку/краш/потерю сети.
3. **Uploader** независимо вычитывает чанки и грузит их **напрямую в Object Storage** через presigned URL (S3-совместимый multipart upload). После успеха помечает чанк как uploaded.
4. **Потеря сети:** чанки копятся в IndexedDB, retry с экспоненциальным backoff. Ничего не теряется.
5. **Перезагрузка / возврат во вкладку:** при старте приложение находит незавершённую сессию и догружает остаток.
6. **Wake Lock API** + обработка `visibilitychange`; баннер «не сворачивайте приложение во время записи».
7. **Finalize:** клиент шлёт «сессия N, чанков M». Django проверяет наличие всех партов, завершает multipart upload в один объект, ставит задачу транскрибации в очередь.

**Почему чанками, а не одним файлом в конце:** 50-минутная запись — десятки МБ; при обрыве в конце теряется вся сессия. Чанки + локальный буфер = единственный надёжный вариант на web.
**Почему напрямую в Object Storage:** дешевле и быстрее; Django не становится прокси для трафика, только выдаёт scoped presigned URL.

---

## 3. AI-пайплайн

1. **Транскрибация:** worker (procrastinate) запускает **SpeechKit v3 async (long audio)** — читает аудио из Object Storage. Стриминг не нужен: сессия длинная, real-time не требуется.
2. **Удаление аудио:** как только транскрипт получен — **аудио удаляется из Object Storage** (принятое решение). Проверка дублируется TTL-уборщиком.
3. **Хранение транскрипта:** «хранить по умолчанию + кнопка удаления + авто-TTL». Поле шифруется в prod. У строки есть `delete_after`.
4. **Генерация:** worker шлёт в **YandexGPT** **только псевдонимизированный текст** (имя/контакты → `[КЛИЕНТ]`). Идентификаторы не уходят.
5. **Выходы** (все — черновики, редактируемые): заметка в формате **DAP** (секции: блок риска, D — Данные, A — Оценка, P — План работы) + **домашнее задание** отдельным блоком. Прочие форматы заметки (SOAP/BIRP/GIRP/free) и отдельные summary/highlights/направления/фокус сняты — модель извлекает факты из транскрипта, а не додумывает.
6. **Дисклеймер** рядом с каждым выходом: «AI генерирует черновик. Проверьте и отредактируйте. Финальная интерпретация и решение — за специалистом».

⚖️ **Открытый compliance-пункт (до beta):** условия SpeechKit и YandexGPT по обучению на ваших данных — нужен тариф/договор с opt-out. Архитектурно уже минимизируем (псевдонимизация + только текст).

---

## 4. Модель данных (черновик схемы)

Все таблицы несут `therapist_id` (tenant). Изоляция — фильтрация queryset в DRF (для MVP достаточно; RLS позже).

| Сущность | Ключевые поля | Заметки |
|---|---|---|
| `therapists` | id, email, password (Django auth), created_at | Штатная Django-аутентификация. |
| `clients` | id, therapist_id, display_name **(enc)**, contact **(enc)**, created_at | PII шифруется на уровне поля (prod). |
| `consents` | id, client_id, therapist_id, scope (recording / ai_processing / transcript_storage), consent_text_version, signed_at, ip, revoked_at | Magic-link подпись = доказательство согласия. |
| `sessions` | id, client_id, therapist_id, format, status (recording→uploading→transcribing→generating→ready), started_at | Конечный автомат статусов. |
| `audio_artifacts` | id, session_id, object_key, multipart_id, status, deleted_at | TRANSIENT. Удаляется после транскрибации. |
| `transcripts` | id, session_id, text **(enc)**, created_at, delete_after, deleted_at | TTL + ручное удаление. |
| `generations` | id, session_id, type (note/homework), ai_draft **(enc)**, edited_text **(enc)**, status (draft/edited), created_at | Черновик и правка специалиста — раздельно. Заметка (note) — DAP, секции risk/data/assessment/plan лежат JSON'ом в ai_draft/edited_text; homework — текст. |
| `audit_log` | id, therapist_id, action, entity, entity_id, at, ip | Обязателен в prod для спец. категории ПД. |

**(enc)** = field-level envelope encryption через KMS. Включено в **prod**; в dev/nonprod поля хранятся как есть (там только синтетика).

**Гейт согласия (архитектурно):** нельзя начать запись без активного (не отозванного) `consents` нужного scope. Проверка — DRF permission на backend, не только в UI.

---

## 5. Безопасность и compliance

- **Резидентность:** всё в `ru-central1` (Object Storage, Managed PostgreSQL, VM, AI-сервисы).
- **Базовое шифрование (везде, по умолчанию, не наша работа):** Managed PostgreSQL шифрует диск; TLS на всех соединениях. Не отключаем.
- **Field-level шифрование (prod):** имя/контакт клиента, транскрипт, генерации — envelope encryption, data key под мастер-ключом в **KMS**. В dev/nonprod не строим.
- **Секреты:** ключи SpeechKit/YandexGPT и БД — в **Lockbox** (prod), env локально. Не в репозитории.
- **Минимизация:** аудио transient; в AI — только псевдонимизированный текст; лишних полей в карточке клиента не храним.
- **TTL-уборщик:** периодическая задача удаляет просроченные транскрипты и осиротевшее аудио.
- **Аудит доступа:** `audit_log` на чтение/изменение клиентских данных (prod).

⚖️ **На юриста (до beta, т.к. beta идёт на prod с реальными клиентами):** обязанности оператора спец. категории ПД для самозанятого (уведомление РКН, форма согласия, политика хранения/удаления, Privacy Policy + Terms). Privacy Policy — 🔴-блокер: нужна до первого реального клиента, и архитектура хранения должна с ней совпадать.

---

## 6. Стек и сервисы Yandex Cloud

| Слой | Выбор | Заметки |
|---|---|---|
| Backend / API | **Django + DRF** | Сильнейший инструмент разработчика. Сквозные инварианты — через DRF permissions / middleware / signals. |
| Фон. задачи | **procrastinate** (Postgres-очередь) | Без Redis/Celery/брокера. Альт.: `django-q2`. |
| Frontend | **Next.js** | Приложение + лендинг в одном проекте. Запись — client-side. |
| Бэк-офис | **Django admin** | Бесплатная операционная консоль на closed beta. |
| Речь + AI | **SpeechKit + YandexGPT** | Один вендор → единый IAM/биллинг/договор. |
| БД | **Managed Service for PostgreSQL** | Отдельный кластер/БД на каждое окружение. |
| Файлы | **Object Storage** (S3-совместимый, multipart, presigned) | Отдельный бакет на окружение. Аудио transient. |
| Ключи/секреты | **KMS** (prod) + **Lockbox** | Envelope encryption + хранение API-ключей. |

Redis/отдельный брокер очередей в MVP не нужны — намеренно срезаем сложность.

---

## 7. Окружения и деплой

**Принцип: паритет через Docker.** Один и тот же compose-набор едет из dev в облако; меняются только переменные (адреса БД, ключи, бакеты).

| Окружение | Где | Данные | Деплой | Field-шифрование |
|---|---|---|---|---|
| **dev** | localhost | синтетика | docker-compose вручную | нет |
| **nonprod** | Yandex Cloud VM | синтетика | авто с ветки | нет |
| **prod** | Yandex Cloud VM | **реальные клиенты (спец. ПД)** | вручную по тегу | **да** |

**dev (localhost):** docker-compose — `web` (Django), `worker` (procrastinate), `db` (Postgres), `minio` (эмулятор Object Storage), `next`. AI-вызовы замоканы; реальный SpeechKit — по желанию. Облако не трогаем.

**nonprod / prod (Yandex Cloud):** по **одной небольшой Compute Cloud VM на окружение** с docker-compose — модель мышления идентична localhost. На VM:
- `web` (Django/gunicorn), `worker` (procrastinate), `next` (фронт), `caddy` (авто-TLS + reverse proxy);
- Caddy маршрутизирует: `app.домен` → Next, `api.домен` → Django;
- **Managed PostgreSQL** — отдельный на окружение (prod полностью изолирован);
- **Object Storage** — свой бакет на окружение;
- **секреты** — из **Lockbox** (prod), инъекция при деплое.

**CI/CD:** GitHub Actions → сборка Docker-образов → push в **Yandex Container Registry** → деплой (SSH на VM: `docker compose pull && up -d`, затем `manage.py migrate`). nonprod — авто с ветки; prod — вручную/по тегу.

**Почему VM, а не Serverless Containers:** worker очереди — долгоживущий процесс, в serverless ложится плохо и всё равно требует «постоянного дома». VM+compose проще целиком, чем «часть serverless, часть VM», и совпадает с localhost.

---

## 8. Порядок реализации (фазы)

- **Фаза 0 — каркас.** Репо, `CLAUDE.md`, `docs/Architecture.md`. Структура: `apps/api` (Django), `apps/web` (Next). docker-compose для dev (Postgres + MinIO + web + worker + next). Auth психолога + tenant.
- **Фаза 1 — ядро данных.** `clients` CRUD, карточка клиента, оболочка `sessions` (без AI), история сессий.
- **Фаза 2 — НАДЁЖНАЯ ЗАПИСЬ (самое рисковое, рано).** MediaRecorder → IndexedDB → presigned multipart в MinIO → recovery → finalize. **Тесты на сбои:** выключение сети на середине, переключение вкладок, перезагрузка, сворачивание на телефоне.
- **Фаза 3 — транскрибация.** SpeechKit async из Object Storage (первые реальные Yandex-креды) → транскрипт в БД → удаление аудио → проверка качества на реальной русской речи.
- **Фаза 4 — генерация.** YandexGPT (псевдонимизация) → DAP-заметка + домашнее задание → UI редактирования черновиков + дисклеймеры + prompt evaluation.
- **Фаза 5 — согласие.** Magic-link подпись + гейт «нет записи без согласия».
- **Фаза 6 — хранение/удаление.** Кнопка удаления транскрипта, авто-TTL, TTL-уборщик, audit_log.
- **Фаза 7 — лендинг и onboarding.** Единый flow: клиент → сессия → запись/транскрипт → результат → сохранить.

Дизайн из Claude Design прикреплять по одному экрану на срез (не всё сразу): дизайн-систему один раз в начале Фазы 1, дальше — фрейм под конкретный экран. У экрана записи в дизайне должны быть состояния «сохранено локально / нет сети / догружаем».

---

## 9. Решения, принятые за вас (оспаривайте)

1. **procrastinate вместо Celery+Redis** — простота важнее «правильной» распределёнки на 10–15 юзерах.
2. **Прямой presigned multipart upload** клиент→Object Storage, Django не прокси.
3. **Field-level шифрование только в prod**, dev/nonprod без него (там нет реальных данных).
4. **VM + docker-compose на окружение** вместо Serverless Containers — из-за долгоживущего worker и паритета с localhost.
5. **Запись в Фазе 2, до AI** — как главный технический риск.

## 10. Открытые риски

- 🔴 **Мобильный фон.** Web не гарантирует запись при свёрнутом приложении. MVP — local-first + предупреждение; нативка позже. Требует вашего осознанного принятия границы.
- ⚖️ **Обучение SpeechKit/YandexGPT** на ваших данных — закрыть тарифом/договором до beta.
- ⚖️ **Обязанности оператора спец. категории ПД** (РКН, согласия, политики) + Privacy Policy — до первого реального клиента (beta на prod!).
- **Качество SpeechKit** на живой терапевтической речи — проверить на реальных записях в Фазе 3.
- **Синхронизация документов:** Notion (Product Brief, MVP Scope) всё ещё упоминает GigaChat — привести к YandexGPT.
