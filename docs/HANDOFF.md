# Передача контекста разработки MVP

**Состояние на:** 3 ноября 2026 года  
**Рабочая ветка:** `codex/mvp-implementation`  
**Последний коммит:** `feat(booking): cancel and reschedule appointments`  
**Рабочее дерево:** чистое.  
**Следующий шаг:** Task 9 — US-ADMIN-02, Telegram-уведомления и список заявок для администратора.

## Как продолжить

1. Откройте этот документ, затем [план реализации](superpowers/plans/2026-11-03-mvp-user-story-implementation.md), [спецификацию](superpowers/specs/2026-11-03-mvp-platform-design.md) и [User Story Map](USER-STORY-MAP.md).
2. Начните с Task 9 в плане. Пользователь одобрил план, pnpm и выбранный стек; ранее он разрешил выполнять необходимые команды самостоятельно.
3. Сначала напишите проверки из Task 9 и убедитесь, что они падают, затем реализуйте доставку outbox в Telegram и admin-список заявок.
4. После реализации обновите чекбоксы плана, `PROJECT.md`, `LOG.md` и этот handoff. Сохраните результат коммитом `feat(admin): notify booking events in Telegram`.
5. Не начинайте следующую историю автоматически, если пользователь попросит остановиться на конкретной границе.

**Task 9 ещё не начиналась.** Outbox уже есть: модель `app/models/admin_notification.py` (таблица `admin_notifications`: `request_id`, `event`, `created_at`, `sent_at`), события пишет `transitions.record()` в той же транзакции, что и переход. План называет файл `notification_outbox.py` и события в верхнем регистре — используйте существующую таблицу и значения `transitions.Event` (`request_created`, `psychologist_confirmed`, `client_confirmed`, `cancelled`, `reschedule_requested` и др.), добавив поля попыток/ошибки доставки миграцией `0007`. Секретов Telegram (bot token, chat ID) пока нет — их нужно запросить у пользователя для ручной проверки.

## Цель продукта и рамки MVP

Проект — собственная площадка для закрытого стартового пула психологов в Казани. Главный приоритет — помочь психологам получать подходящие обращения; поиск и запись клиента — обязательная связанная часть. Целевой первый пул — шесть психологов, целевой срок MVP — 25 декабря 2026 года. Платформе нужно привести хотя бы одного клиента к подтверждённой консультации.

В MVP входят публичный каталог и профили, управление расписанием, гостевая заявка, кабинеты администратора и психолога, подтверждение/предложение времени, Telegram-уведомления администратору. Клиент платит психологу напрямую. Отзывы, блоговая платформа, обучение, супервизия, оплата площадке, видео и интеграции календарей — последующие релизы или бэклог.

Продуктовые ограничения, важные для разработки:

- Онлайн- и очные консультации; цена, форматы, район/метро и свободные интервалы показываются до заявки.
- Точный адрес кабинета нельзя показывать на публичной странице. Сейчас API публичного профиля возвращает только приблизительную локацию.
- Клиентская заявка должна собирать имя и ровно один способ связи; не добавлять свободное поле о здоровье или причине обращения.
- SLA ответа психолога и клиента — по три рабочих часа в окне 08:00–20:00, `Europe/Moscow`; вне окна отсчёт приостанавливается.
- Telegram-уведомления не должны содержать имя, контакт, содержание обращения или иные данные клиента.
- Индексируются только публичные каталог и опубликованные профили. Кабинеты и страницы заявки закрываются от поисковой индексации.
- Не запускать приём реальных данных до выбора российского хостинга и проверки документов/хранения персональных данных с профильным юристом.

## Что уже сделано

### Task 1 — каркас (`ce0e8ba`)

- Инициализирован Git, создана ветка `codex/mvp-implementation`.
- Добавлены frontend Next.js App Router + TypeScript + pnpm, backend FastAPI + Python 3.12 + uv, PostgreSQL в Docker Compose.
- Есть health endpoint `/api/v1/health`, same-origin proxy Next.js, конфигурация окружения, Vitest, Playwright, Ruff и базовая главная.
- Root `.gitignore` исключает зависимости, сборки, секреты, локальную БД и настройки Obsidian.

### Task 2 — US-ADM-01 (`777cc46`)

- Вход с HTTP-only cookie, сессии хранятся в БД по хешу токена; роли `ADMIN` и `PSYCHOLOGIST`.
- Администратор может пригласить психолога, просматривать, менять и публиковать профиль; черновики не доступны через публичный профиль.
- Случайный стартовый пароль психолога требуется сменить при первом входе. Для первого администратора есть команда `uv run python -m app.cli create-admin --email ...` после миграций.
- Добавлена миграция `0001_initial_schema`, проверка e-mail и форматов, frontend API helper.

### Task 3 — US-PSY-01 (`82cab5a`)

- Психолог просматривает и редактирует собственные слоты; администратор управляет слотами выбранного психолога.
- Слот имеет формат `online`/`offline`, статус `available`/`held`/`confirmed` и версию. Изменение использует условный SQL UPDATE по статусу и версии; устаревшая версия или занятый слот дают HTTP 409.
- Удерживаемые и подтверждённые слоты нельзя редактировать. Пересекающееся расписание отклоняется.
- Время из интерфейса Казани преобразуется в UTC для хранения; UI показывает `Europe/Moscow`.
- Добавлена миграция `0002_slots`.

### Task 4 — US-CLIENT-01 (`feat(catalog): publish seo-friendly psychologist pages`)

- `GET /api/v1/public/psychologists?format=&from=&to=` — только опубликованные профили, фильтр по формату и интервалу (профиль попадает, если есть свободный слот в интервале), поле `next_available_at`. `GET /api/v1/public/psychologists/{slug}` — публичные поля и будущие слоты `available` (`id`, `starts_at`, `ends_at`, `format`). Схемы в `backend/app/schemas/public.py`, логика в `backend/app/services/profiles.py`; точного адреса и e-mail в ответах нет.
- SSR: каталог на `/` (фильтры через query `format`, `date` — день по Казани), профиль `/psychologists/[slug]` с title/description/canonical/Open Graph из `features/profile/metadata.ts`. Серверные запросы идут на `API_BASE_URL` напрямую.
- `sitemap.xml` и `robots.txt` динамические, абсолютные URL берутся из `SITE_URL` (добавлена в `.env.example` и compose). Кабинеты, `/login`, `/change-password` закрыты `Disallow` и `noindex` через layout-файлы; `/requests` заранее в `Disallow` для страниц заявки.
- E2E публичных страниц работают против мок-API `frontend/e2e/mock-public-api.mjs` (порт 8100), который Playwright поднимает вторым webServer. Vitest получил алиас `@/`.

### Task 5 — US-CLIENT-02 (`feat(booking): create guest request with atomic slot hold`)

- Модели `BookingRequest` (статусы `awaiting_psychologist`, `awaiting_client`, `confirmed`, `declined`, `expired`, `cancelled`), `RequestToken` (только SHA-256), `StatusHistory` (таблица `booking_status_history`, актор `client/psychologist/admin/system`); миграция `0003_booking_requests`.
- `POST /api/v1/booking-requests`: `extra="forbid"`, ровно один контакт, телефон нормализуется к `+7XXXXXXXXXX`, формат должен совпадать с форматом слота, профиль должен быть опубликован. Захват слота — условный UPDATE `available → held` (и только будущий слот) в одной транзакции с заявкой, токеном и историей. Конфликт: 409, `detail = {message, available_slots}`.
- `psychologist_deadline_at = add_business_hours(now, 3h)` — окно 08:00–20:00 `Europe/Moscow` ежедневно.
- `GET /api/v1/booking-requests/manage/{token}` — статус для клиента без имени, контакта и адреса. Логи — только id.
- Фронтенд: «Записаться» в профиле → `/requests/new?psychologist=&slot=` → `/requests/manage/[token]`. Раздел `/requests` — noindex и `referrer: no-referrer`. `ApiError` теперь хранит `body`.
- Гонка проверена на PostgreSQL: `TEST_DATABASE_URL=postgresql+psycopg://psychology:psychology@localhost:5432/agregator_test uv run --directory backend pytest -k concurrent` (БД создаётся вручную через `psql ... CREATE DATABASE agregator_test`), плюс 6 параллельных HTTP-запросов к uvicorn.

### Task 6 — US-PSY-02 (`feat(psychologist): respond to booking requests`)

- `app/services/booking_actions.py`: `confirm`, `propose_time`, `decline` — условный UPDATE заявки из `awaiting_psychologist` с проверкой владельца и `psychologist_deadline_at > now`; 404 для чужой заявки, 409 для обработанной/просроченной. Подтверждение и альтернатива ставят `client_deadline_at` (+3 рабочих часа), альтернатива ставит `alternative_proposed=True`, меняет `slot_id`, удерживает новый слот и освобождает исходный в одной транзакции.
- `app/jobs/expire_requests.py` — идемпотентное закрытие просроченных `awaiting_psychologist`/`awaiting_client` с освобождением слота (`held → available`). В production нужно запускать по расписанию — пока не настроено (Task 10).
- `add_business_hours` теперь возвращает UTC (на SQLite срок в МСК сдвигался на 3 часа). Тесты подменяют `app.services.clock.now_utc` через monkeypatch.
- Миграция `0004_booking_responses`. Кабинет `/psychologist/requests` — одна страница со списком и действиями (отдельная страница `[id]` из плана не понадобилась); ссылки между «Заявки» и «Моё расписание».
- Психолог видит имя клиента, но не контакт. Ссылку на видеовстречу психолог пока добавить не может — это Task 7.

### Task 7 — US-CLIENT-03 (`feat(client): confirm appointment without account`)

- `POST /api/v1/booking-requests/manage/{token}/confirm` (`bookings.client_confirm`): условный UPDATE `awaiting_client → confirmed` при `client_deadline_at > now`, затем слот `held → confirmed`; история с актором `client`. Неверный токен — 404 `{"detail": "Request not found"}`, поздно или не в том статусе — 409.
- `GET .../manage/{token}` теперь отдаёт `client_deadline_at`, `alternative_proposed`, а `exact_address` (очно) и `meeting_url` (онлайн) — только в статусе `confirmed`.
- `PATCH /api/v1/psychologist/booking-requests/{id}/meeting-link` (`booking_actions.set_meeting_link`): `https://` (иначе 422), только онлайн и активные статусы, только владелец. Колонка `meeting_url`, миграция `0005_meeting_url`.
- UI: кнопка «Подтверждаю запись» и срок на `/requests/manage/[token]`; ссылка открывается с `rel="noopener noreferrer"`. В кабинете психолога — поле «Ссылка на видеовстречу». Мок-API e2e хранит состояния заявок по токенам (`mock-confirm-online`, `mock-confirm-offline`, `mock-confirm-late`).
- `expire_requests` подтверждённые заявки не трогает.

### Task 8 — US-CLIENT-04/US-PSY-03 (`feat(booking): cancel and reschedule appointments`)

- Решения пользователя (записаны в спецификацию): при переносе прежнее время сохраняется до подтверждения нового, просроченное предложение снимается без отмены записи; события для администратора пишутся в outbox уже сейчас.
- `app/services/transitions.py` — общие атомарные шаги: `move_request`, `move_slot`, `hold_slot`, `apply_reschedule`, `drop_reschedule`, `cancel`, `record` (история + событие outbox). Сервисы `bookings.py` (клиент) и `booking_actions.py` (психолог/администратор/истечение) построены на них.
- Статус `reschedule_requested`; поля `pending_slot_id`, `reschedule_initiator` (`client`/`psychologist`), `reschedule_deadline_at`. `StatusActor` переехал в `app/models/booking_request.py` (реэкспорт из `status_history`).
- Клиент: `POST .../manage/{token}/cancel|reschedule|decline-reschedule`; `confirm` также принимает перенос, предложенный психологом. Психолог: `propose-time` на подтверждённой записи = перенос; `confirm`/`decline` на переносе клиента = принять/отклонить; `cancel`. Администратор: `POST /api/v1/admin/booking-requests/{id}/cancel`.
- `expire_requests` на просроченном переносе возвращает запись в `confirmed` и освобождает новое время (событие `reschedule_expired`).
- Адрес и ссылка на встречу видны клиенту в статусах `confirmed` и `reschedule_requested`.
- Миграция `0006_cancel_reschedule`. Второй тест гонки (`test_two_concurrent_reschedules_only_hold_target_once`) проходит на PostgreSQL.

## Следующая история: Task 9 — US-ADMIN-02

- Worker `uv run python -m app.jobs.deliver_notifications`: берёт неотправленные события, шлёт нейтральный текст в Telegram (без имени, контакта и id заявки; ссылка на общий защищённый список), отмечает `sent_at`, считает попытки и хранит ошибку; повторный запуск не дублирует уже отправленное.
- Bot token и chat ID — только из окружения (`.env.example`, `infra/compose.yaml`); в тестах — мок Telegram API.
- `GET /api/v1/admin/booking-requests` с фильтром по статусу и признаком сбоя доставки; страница `/admin/requests` (закрыта от индексации через `admin/layout.tsx`). Администратору здесь нужны имя и контакт клиента — он связывается с клиентом вручную; отсюда же он может отменить запись (эндпоинт уже есть).
- `POST /api/v1/admin/notifications/test` — тестовый сигнал без данных клиентов.

## Стек и команды

- Node: `.nvmrc` содержит 22; менеджер пакетов — pnpm 10 (`frontend/package.json` закрепляет `pnpm@10.18.0`).
- Python: `backend/.python-version` — 3.12.13; зависимости — uv; production-БД — PostgreSQL.
- Локальный Compose: `docker compose -f infra/compose.yaml config` проверяет конфигурацию.
- Backend из корня: `uv run --directory backend pytest`, `uv run --directory backend ruff check .`.
- Frontend из корня: `pnpm --dir frontend run test`, `pnpm --dir frontend exec eslint .`, `pnpm --dir frontend run e2e`, `pnpm --dir frontend run build`.
- Миграции из корня: `uv run --directory backend alembic upgrade head`; проверка дрейфа выполнялась на SQLite через `DATABASE_URL=sqlite:////tmp/agregator-migration-fresh.db ... alembic check`.

## Последние проверки и ограничения

На последнем прогоне после US-CLIENT-04/US-PSY-03:

- `pytest`: 77 passed (плюс два теста гонок на PostgreSQL 17).
- Vitest: 7 passed.
- Playwright: 27 passed.
- Ruff, ESLint и `tsc --noEmit` прошли.
- Next.js production build прошёл.
- Alembic сообщил `No new upgrade operations detected`.
- Docker Compose config валиден.

Основные backend-тесты выполняются на SQLite; гонка захвата слота и миграции `0001–0006` проверены также на PostgreSQL 17 из `infra/compose.yaml`. Тест гонки удаляет таблицы, но не `alembic_version`, поэтому для него используйте отдельную базу: `TEST_DATABASE_URL=postgresql+psycopg://psychology:psychology@localhost:5432/agregator_race uv run --directory backend pytest -k concurrent`, а `agregator_test` — для проверки миграций.

## Связанные документы

- [Текущее состояние проекта](PROJECT.md)
- [Журнал проекта](LOG.md)
- [План реализации](superpowers/plans/2026-11-03-mvp-user-story-implementation.md)
- [Спецификация](superpowers/specs/2026-11-03-mvp-platform-design.md)
- [User Story Map](USER-STORY-MAP.md)
- [Бэклог](BACKLOG.md)
