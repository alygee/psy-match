# Эксплуатация: runbook

Как развернуть, проверить, сопровождать и восстановить платформу. Стек: Caddy (TLS) → Next.js (страницы) и FastAPI (`/api/v1`) → PostgreSQL; фоновые задачи в контейнере `jobs`. Всё описано в `infra/compose.prod.yaml`.

> **Перед приёмом реальных заявок** обязательно: российский хостинг с хранением ПДн в РФ, проверка документов и формы заявки юристом (сейчас в форме нет согласия на обработку ПДн), назначенный администратор на окно 08:00–20:00 по Москве. См. раздел «Готовность к пилоту».

## 1. Сервер и первый запуск

Требования: Linux-сервер с Docker Engine и Compose v2, открытые порты 80 и 443, DNS-запись `A`/`AAAA` домена на сервер (без неё Caddy не получит сертификат).

```sh
git clone <repo> /opt/psy-platform && cd /opt/psy-platform
cp .env.production.example .env.production && chmod 600 .env.production
# заполнить .env.production (раздел 2)
docker compose --env-file .env.production -f infra/compose.prod.yaml up -d --build
docker compose --env-file .env.production -f infra/compose.prod.yaml ps
```

Порядок старта задан в compose: `postgres` (healthcheck) → `migrate` (`alembic upgrade head`, одноразово) → `backend` (healthcheck `/api/v1/health/ready`) и `jobs` → `frontend` → `caddy`.

Создать первого администратора (пароль вводится дважды, 12+ символов):

```sh
docker compose --env-file .env.production -f infra/compose.prod.yaml exec backend python -m app.cli create-admin --email admin@example.ru
```

Дальше администратор входит на `/login` и приглашает психологов в `/admin/psychologists`.

## 2. Переменные окружения (`.env.production`)

| Переменная | Назначение |
| --- | --- |
| `ENVIRONMENT` | `production`: Secure-cookie, закрыты `/docs` и `/openapi.json`, проверка настроек при старте. |
| `SITE_DOMAIN` | Домен для Caddy и TLS, например `psy.example.ru`. |
| `SITE_URL` | Полный адрес `https://…` — canonical, sitemap, ссылки в уведомлениях. Backend не стартует без `https://`. |
| `ACME_EMAIL` | E-mail для Let's Encrypt (обязателен). |
| `SITE_NOINDEX`, `ROBOTS_TAG` | Staging/preview: `true` и `noindex, nofollow` — запрет индексации всего сайта. Production: `false` и `all`. |
| `POSTGRES_DB`, `POSTGRES_USER`, `POSTGRES_PASSWORD` | БД. Пароль по умолчанию (`psychology`) на production запрещён — backend не стартует. Генерация: `openssl rand -base64 32 \| tr -d '/+='`. |
| `TELEGRAM_BOT_TOKEN`, `TELEGRAM_CHAT_ID` | Уведомления администратору. Задаются только вместе. Без них события копятся в очереди. |
| `HTTP_PORT`, `HTTPS_PORT` | Необязательно; по умолчанию 80/443. |

`.env.production` не коммитится (`.gitignore`), права `600`.

## 3. Обновление

```sh
cd /opt/psy-platform
infra/scripts/backup.sh /var/backups/psy           # копия перед обновлением
git pull
docker compose --env-file .env.production -f infra/compose.prod.yaml up -d --build
docker compose --env-file .env.production -f infra/compose.prod.yaml logs migrate   # миграции применились
```

Миграции выполняются автоматически сервисом `migrate` перед стартом backend. Если `migrate` упал, backend не стартует — смотреть `logs migrate`, при необходимости откатить код (`git checkout <предыдущий тег>`) и восстановить копию (раздел 5).

## 4. Проверка доступности

- Снаружи: `curl -I https://$SITE_DOMAIN/` → `200`, заголовки `Strict-Transport-Security`, `X-Frame-Options: DENY`.
- Внутри (наружу закрыты Caddy): `docker compose … exec backend python -c "import urllib.request; print(urllib.request.urlopen('http://127.0.0.1:8000/api/v1/health/ready').read())"` → `{"status":"ok","database":"ok"}`. `/api/v1/health/live` — процесс жив, без проверки БД.
- `docker compose … ps` — `backend` в состоянии `healthy`.
- Внешний мониторинг (например, раз в минуту): `GET https://$SITE_DOMAIN/` должен отдавать `200`.
- После каждого деплоя на **staging** (не на production с живыми данными — скрипт создаёт тестовые записи):
  `python3 -I infra/scripts/smoke.py https://staging.example.ru <admin-email> <admin-password>` — 10 проверок полного пути: публикация, расписание, SEO, заявка, гонка за слот, подтверждения, перенос, отмена, кабинет администратора, заголовки, cookie, закрытые `/docs`.

## 5. Резервные копии и восстановление

Копии содержат персональные данные клиентов: хранить зашифрованными, вне сервера, с ограниченным доступом.

```sh
infra/scripts/backup.sh /var/backups/psy     # pg_dump custom + проверка читаемости; локально хранит 14 дней
```

Ежедневно по cron (пример, 03:30 по серверу):

```
30 3 * * * cd /opt/psy-platform && infra/scripts/backup.sh /var/backups/psy >> /var/log/psy-backup.log 2>&1
```

Дальше копировать `/var/backups/psy` во внешнее хранилище в РФ (зашифрованно, например `age`/`gpg`).

Восстановление (останавливает backend/jobs/frontend, **перезаписывает** базу, спрашивает подтверждение):

```sh
infra/scripts/restore.sh /var/backups/psy/psychology-YYYYMMDDTHHMMSSZ.dump
```

Проверено 3 ноября 2026 года на локальном production-стеке: копия → удаление данных → восстановление → данные и страницы на месте. Восстановление стоит повторять раз в месяц на отдельном стенде.

## 6. Фоновые задачи (`jobs`)

Контейнер раз в минуту выполняет:

- `python -m app.jobs.expire_requests` — закрывает заявки без ответа за 3 рабочих часа (08:00–20:00 Москва), освобождает время; просроченный перенос возвращает запись на прежнее время. Идемпотентно.
- `python -m app.jobs.deliver_notifications` — отправляет события в Telegram (повтор после сбоя: 5 мин → до 1 ч, не более 10 попыток). Без настроек Telegram пишет `WARNING … stay queued`.

Если `jobs` остановлен, заявки не истекают и уведомления не уходят — проверять `docker compose … ps jobs` и `logs --since 10m jobs`.

## 7. Telegram

1. Создать бота у @BotFather, получить токен. Добавить бота в чат администраторов, узнать `chat_id` (например, через `https://api.telegram.org/bot<TOKEN>/getUpdates` после сообщения в чате).
2. Записать `TELEGRAM_BOT_TOKEN` и `TELEGRAM_CHAT_ID` в `.env.production`, перезапустить: `docker compose … up -d backend jobs`.
3. В `/admin/requests` нажать «Проверить Telegram» — в чат придёт тестовое сообщение без данных клиентов.
4. Сообщения нейтральные (тип события + ссылка на `/admin/requests`); имена, контакты и номера заявок в Telegram не передаются.
5. Недоставленные уведомления отмечаются в `/admin/requests` красной плашкой. После первой настройки бот отправит накопившуюся очередь.

## 8. Журналы и персональные данные

- `docker compose … logs -f caddy backend jobs`.
- Caddy пишет JSON-журнал запросов; токены ссылок управления заявкой заменяются на `[redacted]`, cookie не пишутся.
- Журнал запросов uvicorn отключён (`--no-access-log`), приложение пишет только идентификаторы заявок.
- Docker хранит логи контейнеров на диске сервера: настроить ротацию (`/etc/docker/daemon.json`: `"log-driver": "json-file", "log-opts": {"max-size": "20m", "max-file": "5"}`).

## 9. Остановка и восстановление сервиса

- Остановить приём заявок (сайт недоступен): `docker compose … stop caddy`. Данные и фоновые задачи сохраняются.
- Полная остановка: `docker compose … stop`. Запуск: `docker compose … up -d`.
- **Не использовать** `down -v` на production — удаляет том с базой.
- Сбой БД: `logs postgres`; при повреждении — восстановление из копии (раздел 5).
- Утечка секрета: сменить `POSTGRES_PASSWORD` (в БД через `ALTER USER` и в `.env.production`), отозвать токен бота у @BotFather, перезапустить; сессии пользователей можно сбросить `TRUNCATE user_sessions`.

## 10. Готовность к пилоту

Технически готово и проверено (3 ноября 2026 года, локальный production-стек с TLS): TLS и HSTS, закрытые `/docs`, Secure-cookie, проверка небезопасных настроек при старте, миграции при деплое, healthchecks, фоновые задачи, резервное копирование и восстановление, полный smoke-поток.

Требует решения перед живыми данными:

- [ ] Российский хостинг и регион; хранение ПДн в РФ; бюджет.
- [ ] Домен, DNS, `ACME_EMAIL`.
- [ ] Юрист: политика обработки ПДн, согласие в форме заявки (сейчас отсутствует), уведомление Роскомнадзора об обработке ПДн.
- [ ] Внешнее зашифрованное хранилище копий и ежемесячная проверка восстановления.
- [ ] Telegram-бот и чат администраторов; проверка кнопкой «Проверить Telegram».
- [ ] Ответственный администратор на окно 08:00–20:00 по Москве и его замена; контакты ответственных:
  - администратор платформы: _не назначен_;
  - технический ответственный (сервер, копии): _не назначен_.
- [ ] Внешний мониторинг доступности.
- [ ] Прогон `infra/scripts/smoke.py` на staging с итоговой конфигурацией.
