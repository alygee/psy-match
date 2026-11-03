# Передача контекста разработки MVP

**Состояние на:** 3 ноября 2026 года  
**Рабочая ветка:** `codex/mvp-implementation`  
**Последний коммит:** `feat(booking): create guest request with atomic slot hold`  
**Рабочее дерево:** чистое.  
**Следующий шаг:** Task 6 — US-PSY-02, психолог обрабатывает заявку и подтверждает/предлагает время.

## Как продолжить

1. Откройте этот документ, затем [план реализации](superpowers/plans/2026-11-03-mvp-user-story-implementation.md), [спецификацию](superpowers/specs/2026-11-03-mvp-platform-design.md) и [User Story Map](USER-STORY-MAP.md).
2. Начните с Task 6 в плане. Пользователь одобрил план, pnpm и выбранный стек; ранее он разрешил выполнять необходимые команды самостоятельно.
3. Сначала напишите проверки из Task 6 и убедитесь, что они падают, затем реализуйте переходы статусов, задачу истечения сроков и UI кабинета.
4. После реализации обновите чекбоксы плана, `PROJECT.md`, `LOG.md` и этот handoff. Сохраните результат коммитом `feat(psychologist): respond to booking requests`.
5. Не начинайте следующую историю автоматически, если пользователь попросит остановиться на конкретной границе.

**Task 6 ещё не начиналась.** В плане упомянут `backend/tests/test_business_clock.py`; базовые тесты рабочих часов уже есть в `backend/tests/test_clock.py`, а функция — `app.services.clock.add_business_hours` (отдельный `sla.py` можно не создавать, если он будет только обёрткой).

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

## Следующая история: Task 6 — US-PSY-02

- `GET /api/v1/psychologist/booking-requests`; `POST .../{id}/confirm`, `.../{id}/propose-time` (`{alternative_slot_id}`), `.../{id}/decline`. Переходы выполняет только психолог — владелец заявки.
- Подтверждение: статус `awaiting_client`, дедлайн клиента +3 рабочих часа (понадобится поле вроде `client_deadline_at` и миграция `0004`). Альтернатива: исходный слот сразу освобождается, альтернативный атомарно удерживается.
- Идемпотентная задача `uv run python -m app.jobs.expire_requests` закрывает просроченные заявки и освобождает слоты ровно один раз (условный UPDATE по статусу).
- UI кабинета `/psychologist/requests` с таймером SLA; контакт клиента психологу показывать только если это предусмотрено спецификацией (по спецификации клиенту пишет администратор).
- Каждый переход пишет `StatusHistory`. Telegram-уведомления — в Task 9, но точки вызова удобно предусмотреть уже сейчас.

## Стек и команды

- Node: `.nvmrc` содержит 22; менеджер пакетов — pnpm 10 (`frontend/package.json` закрепляет `pnpm@10.18.0`).
- Python: `backend/.python-version` — 3.12.13; зависимости — uv; production-БД — PostgreSQL.
- Локальный Compose: `docker compose -f infra/compose.yaml config` проверяет конфигурацию.
- Backend из корня: `uv run --directory backend pytest`, `uv run --directory backend ruff check .`.
- Frontend из корня: `pnpm --dir frontend run test`, `pnpm --dir frontend exec eslint .`, `pnpm --dir frontend run e2e`, `pnpm --dir frontend run build`.
- Миграции из корня: `uv run --directory backend alembic upgrade head`; проверка дрейфа выполнялась на SQLite через `DATABASE_URL=sqlite:////tmp/agregator-migration-fresh.db ... alembic check`.

## Последние проверки и ограничения

На последнем прогоне после US-CLIENT-02:

- `pytest`: 44 passed (плюс тест гонки на PostgreSQL 17).
- Vitest: 4 passed.
- Playwright: 14 passed.
- Ruff, ESLint и `tsc --noEmit` прошли.
- Next.js production build прошёл.
- Alembic сообщил `No new upgrade operations detected`.
- Docker Compose config валиден.

Основные backend-тесты выполняются на SQLite; гонка захвата слота и миграции `0001–0003` проверены также на PostgreSQL 17 из `infra/compose.yaml`. Новые атомарные переходы (альтернатива, истечение) стоит так же прогонять через `TEST_DATABASE_URL`.

## Связанные документы

- [Текущее состояние проекта](PROJECT.md)
- [Журнал проекта](LOG.md)
- [План реализации](superpowers/plans/2026-11-03-mvp-user-story-implementation.md)
- [Спецификация](superpowers/specs/2026-11-03-mvp-platform-design.md)
- [User Story Map](USER-STORY-MAP.md)
- [Бэклог](BACKLOG.md)
