# MVP агрегатора — план реализации по User Story

> **Для исполнителей:** перед выполнением применить `superpowers:executing-plans` и идти по задачам по порядку. Чекбоксы используются для отслеживания выполнения.

**Цель:** выпустить web-платформу к 25 декабря 2026 года, чтобы шесть приглашённых психологов могли получать заявки через каталог и доводить их до подтверждённой консультации.

**Архитектура:** монорепозиторий с Next.js App Router и TypeScript для публичного каталога и кабинетов, FastAPI REST API для бизнес-логики и PostgreSQL для профилей, слотов и заявок. Backend — модульный монолит; изменения слотов транзакционные, уведомления Telegram идут через сохранённые события/outbox, без отдельной брокерной инфраструктуры.

**Технологии:** Next.js, TypeScript, FastAPI, Python 3.12, PostgreSQL, SQLAlchemy 2, Alembic, pytest, Vitest, Playwright, Docker Compose. Точный production-хостинг в России выбрать до живых клиентских данных; провайдер и бюджет пока не заданы.

**Спецификация:** [MVP platform design](../specs/2026-11-03-mvp-platform-design.md)  
**User Story Map:** [User Story Map](../../USER-STORY-MAP.md)

## Общие ограничения

- Рынок запуска — Казань, Россия; целевой срок — 25 декабря 2026 года.
- MVP должен поддерживать не менее шести приглашённых психологов; клиентские аккаунты и оплата платформой не входят в объём.
- Гостевая заявка собирает имя, ровно один контакт (телефон или e-mail), формат и выбранный интервал; не собирать свободный текст о здоровье или причине обращения.
- Публично показывать цену, доступные интервалы, онлайн/очный формат и приблизительную локацию; точный адрес очной встречи раскрывать после подтверждения.
- SLA ответа психолога — 3 рабочих часа; срок клиента на подтверждение — следующие 3 рабочих часа после подтверждения психологом. Отсчёт идёт ежедневно в окне 08:00–20:00 `Europe/Moscow` и приостанавливается вне окна.
- В новой заявке слот удерживается до ответа психолога. При альтернативном времени исходный слот освобождается сразу, новый удерживается до ответа клиента, не дольше 3 рабочих часов.
- Только одна транзакция может занять доступный слот. Изменение удерживаемого/подтверждённого интервала через расписание запрещено; используется поток переноса.
- При отмене и переносе приложение меняет статус автоматически и уведомляет администратора через Telegram. При переносе подтверждённой записи PM предлагает держать исходный слот до подтверждения нового.
- Telegram не получает имя, контакты, текст обращения или ID заявки; подробности открываются только после входа в кабинет.
- Индексируются только публичный каталог и опубликованные профили; кабинеты и страницы заявки закрыты от индексации.
- До production-запуска проверить документы и хранение персональных данных, выбрать инфраструктуру с размещением первичной базы в России и назначить операционного администратора.
- Отзывы, блог, обучение, супервизия, онлайн-платёж, встроенная видеосвязь, синхронизация календарей и автоматическое распределение обращений не входят в MVP.

## Основные пути файлов

**Frontend**

- `frontend/src/app/page.tsx` — каталог/главная.
- `frontend/src/app/psychologists/[slug]/page.tsx` — SEO-страница психолога.
- `frontend/src/app/booking/[token]/page.tsx` — подтверждение, отмена и перенос без клиентского аккаунта.
- `frontend/src/app/login/page.tsx`, `frontend/src/app/psychologist/**` — вход и кабинет психолога.
- `frontend/src/app/admin/**` — кабинет администратора.
- `frontend/src/features/**` — небольшие клиентские блоки каталога, расписания и управления заявкой.
- `frontend/src/lib/api.ts` — типизированный HTTP-клиент FastAPI.
- `frontend/src/app/sitemap.ts`, `frontend/src/app/robots.ts` — SEO-карта и индексация.

**Backend**

- `backend/app/main.py`, `backend/app/config.py`, `backend/app/db/session.py` — создание API, настройки, подключение БД.
- `backend/app/models/**` и `backend/app/schemas/**` — SQLAlchemy-модели и Pydantic-схемы.
- `backend/app/api/routes/{auth,admin,public,psychologist,booking}.py` — HTTP-интерфейсы по ролям и сценариям.
- `backend/app/services/{auth,profiles,slots,bookings,sla,notifications}.py` — правила сценариев.
- `backend/app/jobs/{expire_requests,deliver_notifications}.py` — обработка истёкших заявок и outbox.
- `backend/alembic/versions/0001_initial_schema.py` — начальная схема БД; последующие миграции нумеруются Alembic.
- `backend/tests/**` — тесты API, сервисов, доступа и гонок по слотам.

**Инфраструктура и проверка**

- `infra/compose.yaml` — локальный запуск frontend, API и PostgreSQL.
- `frontend/e2e/**` — сквозные сценарии в браузере.
- `docs/OPERATIONS-RUNBOOK.md` — выкладка, резервное копирование, проверка Telegram и ручная обработка сбоев.

## User Story и порядок реализации

### Задача 1 — Технический каркас (enabler для всех User Story)

**Файлы:** `frontend/package.json`, `frontend/tsconfig.json`, `frontend/next.config.ts`, `frontend/vitest.config.mts`, `frontend/playwright.config.ts`, `frontend/src/app/{layout,page}.tsx`, `frontend/src/lib/platform-content.ts`, `backend/pyproject.toml`, `backend/app/{main,config}.py`, `backend/app/db/session.py`, `backend/tests/test_health.py`, `infra/compose.yaml`, `.env.example`, `.gitignore`.

**Интерфейсы:** `GET /api/v1/health` возвращает `{"status":"ok"}`; Next.js проксирует `/api/v1/*` на FastAPI по same-origin пути.

- [x] Создать отдельные Next.js и FastAPI приложения; закрепить версии Python/Node и зависимости в lock-файлах.
- [x] Добавить локальный PostgreSQL в Compose, конфигурацию через переменные окружения, health-check и безопасный пример `.env` без секретов.
- [x] Настроить команды `pnpm --dir frontend run test`, `pnpm --dir frontend run e2e`, `uv run --directory backend pytest`, `pnpm --dir frontend run build`, `uv run --directory backend ruff check .`.
- [x] Написать `backend/tests/test_health.py::test_health_returns_ok`, `frontend/src/lib/platform-content.test.ts::names_the_psychology_platform_and_its_launch_city` и `frontend/e2e/health.spec.ts::health_page_loads`; проверить, что публичное приложение и API доступны в локальном окружении.
- [x] Запустить `uv run --directory backend pytest tests/test_health.py -q`, `pnpm --dir frontend run test`, `pnpm --dir frontend exec playwright test --project=chromium` и `pnpm --dir frontend run build`; ожидается успешный ответ health, тест страницы и успешная сборка frontend.
- [x] Зафиксировать каркас отдельным коммитом `chore: scaffold web platform`.

### Задача 2 — US-ADM-01: администратор приглашает психолога и публикует профиль

**Файлы:** `backend/app/models/{user,psychologist_profile}.py`, `backend/app/schemas/{auth,profile}.py`, `backend/app/services/{auth,profiles}.py`, `backend/app/api/routes/{auth,admin}.py`, `backend/app/security/{passwords,tokens,sessions}.py`, `backend/alembic/versions/0001_initial_schema.py`, `backend/tests/test_admin_profiles.py`, `frontend/src/app/login/page.tsx`, `frontend/src/app/admin/psychologists/page.tsx`, `frontend/src/app/admin/psychologists/[id]/page.tsx`, `frontend/src/lib/api.ts`.

**Интерфейсы:**

- `POST /api/v1/auth/login` принимает `{email, password}` и выставляет защищённую HTTP-only сессию.
- `POST /api/v1/admin/psychologists` создаёт приглашённый аккаунт и профиль.
- `PATCH /api/v1/admin/psychologists/{id}` обновляет сведения; `POST .../{id}/publish` публикует профиль.
- Профиль содержит slug, публичное имя/описание, цену, форматы, район/метро, закрытый точный адрес, статус публикации.

- [x] Написать тесты `test_admin_can_invite_psychologist`, `test_psychologist_cannot_publish_profile`, `test_unpublished_profile_is_not_public`, `test_login_rejects_invalid_password`.
- [x] Запустить `uv run --directory backend pytest tests/test_admin_profiles.py -q`; тесты должны упасть до реализации.
- [x] Реализовать роли `ADMIN` и `PSYCHOLOGIST`, хеширование паролей, одноразовое приглашение и сессию в БД; защищать admin routes зависимостью `require_role(ADMIN)`.
- [x] Создать миграцию пользователей/профилей; реализовать создание, изменение и публикацию профиля.
- [x] Собрать минимальный admin UI для приглашения и публикации; добавить ошибку доступа и формы с серверной валидацией.
- [x] Повторить `uv run --directory backend pytest tests/test_admin_profiles.py -q` и `pnpm --dir frontend exec playwright test --project=chromium`; ожидается успешное создание и публикация, отказ психологу и корректный login.
- [x] Зафиксировать коммитом `feat(admin): onboard psychologists`.

### Задача 3 — US-PSY-01: психолог управляет доступными слотами

**Файлы:** `backend/app/models/slot.py`, `backend/app/schemas/slot.py`, `backend/app/services/slots.py`, `backend/app/api/routes/psychologist.py`, `backend/tests/test_psychologist_slots.py`, `frontend/src/app/psychologist/schedule/page.tsx`, `frontend/src/features/schedule/**`.

**Интерфейсы:** `GET /api/v1/psychologist/slots`; `POST /api/v1/psychologist/slots` с `{starts_at, ends_at, format}`; `PATCH /api/v1/psychologist/slots/{slot_id}`. Для администратора: `POST /api/v1/admin/psychologists/{id}/slots` и `PATCH /api/v1/admin/slots/{slot_id}`. Слот имеет статус `AVAILABLE`, `HELD`, `CONFIRMED` и целочисленную `version`.

- [x] Написать тесты `test_psychologist_sees_only_own_slots`, `test_psychologist_can_create_slot`, `test_admin_can_manage_available_slot`, `test_held_slot_cannot_be_edited`, `test_stale_slot_version_returns_conflict`.
- [x] Запустить `uv run --directory backend pytest tests/test_psychologist_slots.py -q`; ожидается отказ до реализации.
- [x] Добавить таблицу слотов и API, проверяющий владельца и `version`; изменение разрешать только для `AVAILABLE`.
- [x] Собрать кабинет расписания с добавлением/редактированием слотов; отображать удерживаемые интервалы как занятые/недоступные.
- [x] Повторить тесты и `pnpm --dir frontend exec playwright test --project=chromium`; ожидается отсутствие чужих слотов и отказ на редактирование удерживаемого слота.
- [x] Зафиксировать `feat(psychologist): manage availability`.

### Задача 4 — US-CLIENT-01: клиент находит специалиста через SEO-каталог

**Файлы:** `backend/app/api/routes/public.py`, `backend/app/services/profiles.py`, `backend/tests/test_public_profiles.py`, `frontend/src/app/page.tsx`, `frontend/src/app/psychologists/[slug]/page.tsx`, `frontend/src/app/sitemap.ts`, `frontend/src/app/robots.ts`, `frontend/src/features/catalog/**`, `frontend/src/features/profile/**`, `frontend/e2e/public-catalog.spec.ts`.

**Интерфейсы:** `GET /api/v1/public/psychologists?format=&from=&to=` возвращает только `PUBLISHED`; `GET /api/v1/public/psychologists/{slug}` возвращает публичные поля и доступные слоты, но не точный адрес или контакты.

- [x] Написать `test_public_list_contains_published_only`, `test_public_profile_hides_exact_address`, `test_public_profile_has_available_slots`, `test_metadata_exists_for_profile`.
- [x] Запустить `uv run --directory backend pytest tests/test_public_profiles.py -q` и `pnpm --dir frontend exec playwright test --project=chromium`; ожидается падение тестов до реализации.
- [x] Сделать публичный API каталога/профиля и серверно отрендеренные страницы каталога и профиля.
- [x] Добавить индивидуальные title/description и Open Graph для опубликованного профиля, динамический sitemap; запретить индексацию кабинетов и страниц заявки.
- [x] Проверить мобильное отображение, формат/свободное время, цену и приблизительную локацию; убедиться, что в HTML, sitemap и metadata нет точного адреса.
- [x] Запустить тесты и `pnpm --dir frontend run build`; зафиксировать `feat(catalog): publish seo-friendly psychologist pages`.

### Задача 5 — US-CLIENT-02: клиент отправляет гостевую заявку, слот удерживается атомарно

**Файлы:** `backend/app/models/{booking_request,request_token,status_history}.py`, `backend/app/schemas/booking.py`, `backend/app/services/bookings.py`, `backend/app/api/routes/booking.py`, `backend/app/services/clock.py`, `backend/tests/test_booking_creation.py`, `backend/alembic/versions/0002_booking_requests.py`, `frontend/src/features/booking/**`, `frontend/e2e/guest-booking.spec.ts`.

**Интерфейсы:** `POST /api/v1/booking-requests` принимает `{slot_id, format, client_name, contact_type, contact_value}` и возвращает `{request_id, status, manage_token}`. Уникальный токен клиента хранится только в виде хеша. API использует транзакцию и условный переход слота `AVAILABLE → HELD`.

- [x] Написать `test_guest_can_request_available_slot`, `test_contact_type_requires_matching_value`, `test_request_does_not_store_free_text`, `test_two_concurrent_requests_only_hold_slot_once`, `test_request_hides_pii_from_response_url_and_logs`.
- [x] Запустить `uv run --directory backend pytest tests/test_booking_creation.py -q`; до реализации проверки должны падать.
- [x] Создать модель заявки/истории статусов/токена; транзакционно создать заявку и удержать слот. При конфликте вернуть HTTP 409 с безопасным сообщением и актуальным списком доступных интервалов.
- [x] Рассчитать `psychologist_deadline_at` в рабочих часах `Europe/Moscow`, приостанавливая таймер вне 08:00–20:00.
- [x] Собрать форму без клиентской регистрации и страницы статуса/управления по непрозрачному токену; не помещать персональные данные в URL или события аналитики.
- [x] Запустить backend-тесты и `pnpm --dir frontend exec playwright test --project=chromium`; проверить гонку минимум двумя реальными запросами к тестовой PostgreSQL.
- [x] Зафиксировать `feat(booking): create guest request with atomic slot hold`.

### Задача 6 — US-PSY-02: психолог обрабатывает запрос и подтверждает/предлагает время

**Файлы:** `backend/app/services/{bookings,sla}.py`, `backend/app/api/routes/psychologist.py`, `backend/app/jobs/expire_requests.py`, `backend/tests/test_psychologist_booking_actions.py`, `backend/tests/test_business_clock.py`, `frontend/src/app/psychologist/requests/page.tsx`, `frontend/src/app/psychologist/requests/[id]/page.tsx`, `frontend/e2e/psychologist-responds.spec.ts`.

**Интерфейсы:** `GET /api/v1/psychologist/booking-requests`; `POST /api/v1/psychologist/booking-requests/{id}/confirm`; `POST .../{id}/propose-time` с `{alternative_slot_id}`; `POST .../{id}/decline`. Только владелец заявки может выполнить переход.

- [x] Написать `test_request_visible_only_to_assigned_psychologist`, `test_confirm_moves_request_to_waiting_client`, `test_proposal_releases_original_and_holds_alternative`, `test_deadline_pauses_at_2000_and_resumes_at_0800`, `test_expired_request_releases_slot_once`.
- [x] Запустить `uv run --directory backend pytest tests/test_psychologist_booking_actions.py tests/test_business_clock.py -q`; ожидается отказ до реализации.
- [x] Реализовать разрешённые переходы статусов и транзакционные изменения слотов; при подтверждении психолога установить новый дедлайн клиента на 3 рабочих часа.
- [x] Реализовать идемпотентную периодическую задачу `uv run python -m app.jobs.expire_requests`; задача закрывает просроченные заявки и освобождает слоты один раз.
- [x] Добавить UI заявок с таймером SLA и действиями подтверждения/альтернативы/отклонения.
- [x] Запустить указанные pytest и `pnpm --dir frontend exec playwright test --project=chromium`; проверить границы 19:00, 20:00 и 08:00 Казани.
- [x] Зафиксировать `feat(psychologist): respond to booking requests`.

### Задача 7 — US-CLIENT-03: клиент подтверждает время без регистрации

**Файлы:** `backend/app/api/routes/booking.py`, `backend/app/services/bookings.py`, `backend/tests/test_client_booking_actions.py`, `frontend/src/app/booking/[token]/page.tsx`, `frontend/e2e/client-confirms-booking.spec.ts`.

**Интерфейсы:** `GET /api/v1/client-booking/{token}` показывает только сведения, нужные клиенту; `POST .../{token}/confirm` подтверждает запись; при тайм-ауте состояние меняется через общую SLA-задачу. Токен действует, пока заявка ожидает действия клиента или открыта для управления записью. `PATCH /api/v1/psychologist/booking-requests/{id}/meeting-link` позволяет психологу добавить `meeting_url`; клиент видит его только после подтверждения записи. Точный адрес очной встречи также раскрывается только после подтверждения.

- [x] Написать `test_client_confirms_with_valid_token`, `test_invalid_token_reveals_no_booking_data`, `test_confirmation_after_deadline_is_rejected`, `test_client_deadline_is_three_working_hours_after_psychologist_confirmation`, `test_exact_address_and_meeting_url_hidden_until_confirmation`.
- [x] Запустить `uv run --directory backend pytest tests/test_client_booking_actions.py -q`; ожидать падение до реализации.
- [x] Реализовать клиентский переход в `CONFIRMED`, зафиксировать подтверждённый слот и вернуть точный адрес/внешнюю ссылку для видеосвязи только после перехода; психолог добавляет ссылку в кабинете, клиентские уведомления по телефону/e-mail администратор отправляет вручную.
- [x] Добавить страницу подтверждения с понятным статусом и защитой от индексации/referrer leakage.
- [x] Запустить pytest и `pnpm --dir frontend exec playwright test --project=chromium`; проверить валидный/истёкший токен и отсутствие точного адреса/ссылки на видеовстречу до подтверждения.
- [x] Зафиксировать `feat(client): confirm appointment without account`.

### Задача 8 — US-CLIENT-04/US-PSY-03: клиент или психолог отменяет/переносит запись

**Файлы:** `backend/app/models/status_history.py`, `backend/app/schemas/booking.py`, `backend/app/services/bookings.py`, `backend/app/api/routes/booking.py`, `backend/app/api/routes/psychologist.py`, `backend/tests/test_cancellation_reschedule.py`, `frontend/src/app/booking/[token]/page.tsx`, `frontend/src/app/psychologist/requests/[id]/page.tsx`, `frontend/e2e/cancel-reschedule.spec.ts`.

**Интерфейсы:** `POST /api/v1/client-booking/{token}/cancel`; `POST .../{token}/reschedule`; психологские действия — `POST /api/v1/psychologist/booking-requests/{id}/cancel` и `POST .../{id}/propose-time`. Каждое действие создаёт запись истории `{from_status, to_status, actor_role, created_at}`.

- [x] Написать `test_cancel_releases_confirmed_slot_and_changes_status`, `test_reschedule_keeps_old_slot_until_new_time_confirmed`, `test_reschedule_proposal_uses_atomic_slot_hold`, `test_cancel_creates_admin_notification_event`, `test_reschedule_creates_admin_notification_event`.
- [x] Запустить `uv run --directory backend pytest tests/test_cancellation_reschedule.py -q`; ожидается отказ до реализации.
- [x] Реализовать отмену с автоматическим статусом `CANCELLED`, освобождением слота и записью инициатора. Действие доступно клиенту по секретной ссылке, психологу в кабинете, администратору в кабинете.
- [x] Реализовать перенос подтверждённой записи: статус `RESCHEDULE_REQUESTED`; старый слот остаётся подтверждённым до принятия нового; предложенное время удерживается атомарно; при клиентском подтверждении старый слот освобождается в одной транзакции.
- [x] Добавить UI переноса/отмены с подтверждением необратимого действия и текущим статусом.
- [x] Запустить backend-тесты и `pnpm --dir frontend exec playwright test --project=chromium`; проверить повторный клик и конкурентный захват нового слота.
- [x] Зафиксировать `feat(booking): cancel and reschedule appointments`.

### Задача 9 — US-ADMIN-02: администратор получает Telegram-уведомления и контролирует заявки

**Файлы:** `backend/app/models/notification_outbox.py`, `backend/app/services/notifications.py`, `backend/app/integrations/telegram.py`, `backend/app/jobs/deliver_notifications.py`, `backend/app/api/routes/admin.py`, `backend/tests/test_admin_notifications.py`, `frontend/src/app/admin/requests/page.tsx`, `infra/compose.yaml`, `.env.example`.

**Интерфейсы:** доменные переходы создают outbox-события `BOOKING_REQUEST_CREATED`, `PSYCHOLOGIST_CONFIRMED`, `CLIENT_CONFIRMED`, `BOOKING_CANCELLED`, `RESCHEDULE_REQUESTED`. `GET /api/v1/admin/booking-requests` отдаёт подробности только авторизованному администратору. `POST /api/v1/admin/notifications/test` посылает тестовый сигнал без данных клиентов.

- [x] Написать `test_each_required_transition_enqueues_notification`, `test_telegram_message_contains_no_client_data_or_request_id`, `test_delivery_failure_is_retryable`, `test_notification_does_not_duplicate_on_worker_retry`.
- [x] Запустить `uv run --directory backend pytest tests/test_admin_notifications.py -q`; тесты должны падать до реализации.
- [x] Создавать событие outbox в той же транзакции, что и смену статуса; доставлять Telegram-сигнал отдельным worker после commit; хранить число попыток и результат доставки.
- [x] Сформировать нейтральный текст уведомления и ссылку на общий защищённый список заявок (без ID/PII в сообщении); секреты bot token/chat ID читать только из окружения.
- [x] Добавить admin-список заявок с фильтром по статусу и индикацией сбоя Telegram-доставки.
- [ ] Запустить pytest и проверить интеграцию с mock Telegram API (сделано); отдельно выполнить ручную проверку с тестовым ботом после получения секретов (ожидает токен и chat ID).
- [x] Зафиксировать `feat(admin): notify booking events in Telegram`.

### Задача 10 — US-OPS-01: оператор готовит production и сопровождает запуск

**Файлы:** `infra/compose.yaml`, `infra/Caddyfile`, `docs/OPERATIONS-RUNBOOK.md`, `.env.example`, `backend/app/config.py`, `frontend/next.config.ts`.

- [x] Документировать переменные окружения, создание admin, миграции, backup/restore PostgreSQL, Telegram, истечение заявок и проверку доступности.
- [x] Добавить readiness/liveness endpoints и закрыть Swagger/OpenAPI или защитить его на production.
- [x] Настроить TLS, same-origin proxy `/api/v1`, production cookies и выключить индексацию preview/staging.
- [ ] Перед живыми данными выбрать российский hosting provider/region, проверить резервное копирование и согласовать бюджет; пока это не сделано, не подключать реальные заявки.
- [x] Выполнить `uv run --directory backend pytest`, `pnpm --dir frontend run test`, `pnpm --dir frontend exec playwright test --project=chromium`, `pnpm --dir frontend run build` и `docker compose -f infra/compose.yaml config`; ожидается отсутствие ошибок.
- [ ] Провести ручной smoke-check полного потока: опубликованный профиль → заявка → ответ психолога → подтверждение клиента → отмена/перенос → Telegram без данных клиента. (Выполнено на локальном production-стеке через `infra/scripts/smoke.py`, 10/10; осталось повторить на staging и проверить Telegram с настоящим ботом.)
- [ ] Зафиксировать runbook, контакты ответственных и процедуру остановки/восстановления сервиса; отметить готовность к пилоту только после юридической проверки и назначения администратора на окно 08:00–20:00. (Runbook и процедуры — `docs/OPERATIONS-RUNBOOK.md`; контакты ответственных, юрист и хостинг ждут решений пользователя.)

## Review Focus

1. **Одновременные запросы/изменения одного слота:** конкурентный тест в Задаче 5 и `test_stale_slot_version_returns_conflict` в Задаче 3 подтверждают только одного победителя.
2. **SLA через границу дня:** тесты `test_deadline_pauses_at_2000_and_resumes_at_0800` и `test_client_deadline_is_three_working_hours_after_psychologist_confirmation` проверяют точное время `Europe/Moscow`.
3. **Чужой доступ к заявкам/слотам:** тесты из Задач 2, 3, 6 и 7 проверяют роли, владение заявкой и нераскрытие данных при неверном токене.
4. **Утечка персональных данных:** тесты Задач 5 и 9 проверяют ответ API, URL, логи и Telegram payload; чувствительные сведения не должны появиться ни в одном из них.
5. **Повторные действия и сбои интеграций:** тесты Задач 7–9 проверяют повторный confirm/cancel, повторную доставку outbox и то, что сбой Telegram не откатывает статус записи.

## Критические зависимости и контрольные точки

1. Закрепить техстек, владельца разработки и ответственного за production до реализации Задачи 1.
2. До клиентской записи должны работать публикация психолога, актуальные слоты, авторизация психолога и атомарное удержание слота (Задачи 2–5).
3. До пилота обязаны быть готовы кабинет психолога, SLA, клиентское подтверждение, Telegram, перенос/отмена и ручная операционная процедура (Задачи 6–10).
4. Хостинг и бюджет пока открыты; production-выкладка блокируется до выбора российского региона, сметы и правовой проверки. Локальная разработка и тестовый стенд могут идти параллельно.
5. Сроки по задачам назначить после подтверждения команды и доступных часов; сейчас нельзя обещать календарный график, поскольку технические исполнители и бюджет не назначены.

## Принятые допущения плана

- В проекте пока нет исходного кода; директории `frontend/`, `backend/` и `infra/` создаются с нуля.
- Frontend использует pnpm; Python-зависимости управляются `uv`; тесты: pytest, Vitest и Playwright. Next.js официально описывает Vitest и Playwright в разделе testing; FastAPI документирует TestClient/pytest-интеграцию: [Next.js testing](https://nextjs.org/docs/app/guides/testing), [FastAPI testing](https://fastapi.tiangolo.com/tutorial/testing/), [Vitest](https://vitest.dev/guide/), [Playwright](https://playwright.dev/docs/intro).
- Для клиентских действий используется случайный bearer-token в ссылке, хранящийся в БД только как хеш; отправку ссылки клиенту выполняет администратор вручную по выбранному контакту.
- При переносе подтверждённой записи старый слот остаётся занят до подтверждения нового времени. Это предложение PM; платежи, штрафы, возвраты и юридические условия отмены остаются вне платформенной логики до отдельного решения.
- Production provider, бюджет, дизайн-система, договоры и правила допуска психологов являются предпосылками/параллельными работами, не выводятся из технических задач плана.
