# Передача контекста разработки MVP

**Состояние на:** 3 ноября 2026 года  
**Рабочая ветка:** `codex/mvp-implementation`  
**Последний коммит:** `feat(catalog): publish seo-friendly psychologist pages`  
**Рабочее дерево:** чистое.  
**Следующий шаг:** Task 5 — US-CLIENT-02, гостевая заявка с атомарным удержанием слота.

## Как продолжить

1. Откройте этот документ, затем [план реализации](superpowers/plans/2026-11-03-mvp-user-story-implementation.md), [спецификацию](superpowers/specs/2026-11-03-mvp-platform-design.md) и [User Story Map](USER-STORY-MAP.md).
2. Начните с Task 5 в плане. Пользователь одобрил план, pnpm и выбранный стек; ранее он разрешил выполнять необходимые команды самостоятельно.
3. Сначала напишите проверки из Task 5 и убедитесь, что они падают, затем реализуйте модель заявки, API и форму.
4. После реализации обновите чекбоксы плана, `PROJECT.md`, `LOG.md` и этот handoff. Сохраните результат коммитом `feat(booking): create guest request with atomic slot hold`.
5. Не начинайте следующую историю автоматически, если пользователь попросит остановиться на конкретной границе.

**Task 5 ещё не начиналась.** В плане миграция названа `0002_booking_requests`, но `0002` уже занят слотами — используйте `0003_booking_requests`.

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

## Следующая история: Task 5 — US-CLIENT-02

- `POST /api/v1/booking-requests` принимает `{slot_id, format, client_name, contact_type, contact_value}` и возвращает `{request_id, status, manage_token}`; токен хранится только хешем.
- Транзакционный условный переход слота `AVAILABLE → HELD`; конфликт — HTTP 409 с безопасным сообщением и актуальными свободными интервалами.
- `psychologist_deadline_at` считается в рабочих часах 08:00–20:00 `Europe/Moscow`.
- Форма без регистрации, ровно один способ связи, без свободного текста; персональные данные не попадают в URL и аналитику. Страницы заявки — под `/requests` (уже в robots `Disallow`), добавить им `noindex`.
- Обязательно проверить гонку минимум двумя реальными запросами к PostgreSQL (до сих пор тесты только на SQLite).
- Профиль уже отдаёт `slots[].id`; кнопку записи можно добавить на `frontend/src/app/psychologists/[slug]/page.tsx`.

## Стек и команды

- Node: `.nvmrc` содержит 22; менеджер пакетов — pnpm 10 (`frontend/package.json` закрепляет `pnpm@10.18.0`).
- Python: `backend/.python-version` — 3.12.13; зависимости — uv; production-БД — PostgreSQL.
- Локальный Compose: `docker compose -f infra/compose.yaml config` проверяет конфигурацию.
- Backend из корня: `uv run --directory backend pytest`, `uv run --directory backend ruff check .`.
- Frontend из корня: `pnpm --dir frontend run test`, `pnpm --dir frontend exec eslint .`, `pnpm --dir frontend run e2e`, `pnpm --dir frontend run build`.
- Миграции из корня: `uv run --directory backend alembic upgrade head`; проверка дрейфа выполнялась на SQLite через `DATABASE_URL=sqlite:////tmp/agregator-migration-fresh.db ... alembic check`.

## Последние проверки и ограничения

На последнем прогоне после US-CLIENT-01:

- `pytest`: 21 passed.
- Vitest: 4 passed.
- Playwright: 11 passed.
- Ruff, ESLint и `tsc --noEmit` прошли.
- Next.js production build прошёл.
- Alembic сообщил `No new upgrade operations detected`.
- Docker Compose config валиден.

Backend-тесты и проверка схемы выполнялись на SQLite; контейнер PostgreSQL и реальные PostgreSQL-конкурентные сценарии пока не запускались. Проверить гонки на PostgreSQL в истории атомарного захвата слота.

## Связанные документы

- [Текущее состояние проекта](PROJECT.md)
- [Журнал проекта](LOG.md)
- [План реализации](superpowers/plans/2026-11-03-mvp-user-story-implementation.md)
- [Спецификация](superpowers/specs/2026-11-03-mvp-platform-design.md)
- [User Story Map](USER-STORY-MAP.md)
- [Бэклог](BACKLOG.md)
