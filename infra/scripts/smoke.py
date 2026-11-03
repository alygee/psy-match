"""Smoke-проверка стека через Caddy (HTTPS): весь путь от публикации психолога до отмены записи.

Создаёт тестовые данные (психолог smoke.psy@example.ru, заявка). Запускать на staging или на
свежем стеке перед открытием доступа, НЕ на production с живыми данными.

    python3 -I infra/scripts/smoke.py https://staging.example.ru ADMIN_EMAIL ADMIN_PASSWORD
    INSECURE_TLS=1 python3 -I infra/scripts/smoke.py https://localhost:8443 ...   # самоподписанный сертификат
"""

import http.cookiejar
import json
import os
import ssl
import sys
import urllib.error
import urllib.request
from datetime import UTC, datetime, timedelta

BASE = sys.argv[1].rstrip("/")
ADMIN_EMAIL, ADMIN_PASSWORD = sys.argv[2], sys.argv[3]
CTX = ssl.create_default_context()
if os.environ.get("INSECURE_TLS") == "1":  # только для локального самоподписанного сертификата
    CTX.check_hostname = False
    CTX.verify_mode = ssl.CERT_NONE
EXACT_ADDRESS = "ул. Smoke, д. 7"
CLIENT_EMAIL = "smoke.client@example.org"
checks: list[str] = []


def session() -> urllib.request.OpenerDirector:
    return urllib.request.build_opener(
        urllib.request.HTTPSHandler(context=CTX),
        urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar()),
    )


def call(opener, method: str, path: str, body: object | None = None, expect: int = 200):
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(BASE + path, data=data, method=method)
    if data is not None:
        req.add_header("Content-Type", "application/json")
    try:
        resp = opener.open(req)
        status, raw, headers = resp.status, resp.read(), resp.headers
    except urllib.error.HTTPError as err:
        status, raw, headers = err.code, err.read(), err.headers
    assert status == expect, f"{method} {path}: {status} != {expect}: {raw[:300]!r}"
    text = raw.decode()
    try:
        return json.loads(text) if text else None, headers, text
    except json.JSONDecodeError:
        return None, headers, text


def ok(name: str) -> None:
    checks.append(name)
    print("OK ", name)


anon = session()
admin = session()
psy = session()

# --- Периметр ---------------------------------------------------------------
for path in ("/docs", "/openapi.json", "/api/v1/openapi.json", "/api/v1/health/ready"):
    call(anon, "GET", path, expect=404)
ok("Swagger/OpenAPI и служебные health-проверки закрыты снаружи")
_, headers, _ = call(anon, "GET", "/")
assert "max-age" in headers["Strict-Transport-Security"]
assert headers["X-Frame-Options"] == "DENY" and headers["X-Content-Type-Options"] == "nosniff"
assert headers["X-Robots-Tag"] == "all"
assert "Server" not in headers and "X-Powered-By" not in headers
ok("HSTS, защитные заголовки, без Server/X-Powered-By")

# --- Администратор публикует психолога ---------------------------------------
_, headers, _ = call(admin, "POST", "/api/v1/auth/login", {"email": ADMIN_EMAIL, "password": ADMIN_PASSWORD})
cookie = headers["Set-Cookie"].lower()
assert "secure" in cookie and "httponly" in cookie and "samesite=lax" in cookie
ok("cookie сессии Secure, HttpOnly, SameSite=Lax")
invited, _, _ = call(admin, "POST", "/api/v1/admin/psychologists", {
    "email": "smoke.psy@example.ru", "display_name": "Смоук Психолог", "slug": "smoke-psy",
    "price_rub": 3000, "formats": ["online", "offline"], "neighborhood": "Вахитовский район",
    "exact_address": EXACT_ADDRESS,
}, expect=201)
psy_id = invited["id"] if "id" in invited else invited["user_id"]
call(admin, "POST", f"/api/v1/admin/psychologists/{psy_id}/publish")
ok("приглашение и публикация психолога")

# --- Психолог: смена пароля и расписание ----------------------------------------
call(psy, "POST", "/api/v1/auth/login", {"email": "smoke.psy@example.ru", "password": invited["temporary_password"]})
call(psy, "POST", "/api/v1/auth/change-password",
     {"current_password": invited["temporary_password"], "new_password": "smoke-new-password-1"}, expect=204)
start = (datetime.now(UTC) + timedelta(days=3)).replace(hour=7, minute=0, second=0, microsecond=0)
slots = []
for offset in (0, 1):
    s = start + timedelta(days=offset)
    slot, _, _ = call(psy, "POST", "/api/v1/psychologist/slots", {
        "starts_at": s.isoformat(), "ends_at": (s + timedelta(hours=1)).isoformat(), "format": "offline",
    }, expect=201)
    slots.append(slot)
ok("первый вход психолога со сменой пароля, создание слотов")

# --- Публичные страницы и SEO ------------------------------------------------
_, _, home = call(anon, "GET", "/")
_, _, profile_html = call(anon, "GET", "/psychologists/smoke-psy")
_, _, sitemap = call(anon, "GET", "/sitemap.xml")
_, _, robots = call(anon, "GET", "/robots.txt")
assert "Смоук Психолог" in home and "Смоук Психолог — психолог в Казани" in profile_html
assert EXACT_ADDRESS not in home + profile_html + sitemap
assert f"{BASE}/psychologists/smoke-psy" in sitemap and "Disallow: /admin" in robots
ok("SSR-каталог, профиль, sitemap, robots; точного адреса нет")

# --- Заявка → ответ психолога → подтверждение клиента ------------------------
created, _, _ = call(anon, "POST", "/api/v1/booking-requests", {
    "slot_id": slots[0]["id"], "format": "offline", "client_name": "Смоук Клиент",
    "contact_type": "email", "contact_value": CLIENT_EMAIL,
}, expect=201)
call(anon, "POST", "/api/v1/booking-requests", {
    "slot_id": slots[0]["id"], "format": "offline", "client_name": "Второй",
    "contact_type": "phone", "contact_value": "+79170000000",
}, expect=409)
token = created["manage_token"]
_, headers, page = call(anon, "GET", f"/requests/manage/{token}")
assert "noindex" in page and 'content="no-referrer"' in page
ok("гостевая заявка, повторный захват слота — 409, страница статуса noindex/no-referrer")
call(psy, "POST", f"/api/v1/psychologist/booking-requests/{created['request_id']}/confirm")
status, _, _ = call(anon, "GET", f"/api/v1/booking-requests/manage/{token}")
assert status["exact_address"] is None
call(anon, "POST", f"/api/v1/booking-requests/manage/{token}/confirm")
status, _, _ = call(anon, "GET", f"/api/v1/booking-requests/manage/{token}")
assert status["status"] == "confirmed" and status["exact_address"] == EXACT_ADDRESS
ok("психолог подтвердил, клиент подтвердил; адрес раскрыт только после подтверждения")

# --- Перенос и отмена --------------------------------------------------------
call(psy, "POST", f"/api/v1/psychologist/booking-requests/{created['request_id']}/propose-time",
     {"alternative_slot_id": slots[1]["id"]})
call(anon, "POST", f"/api/v1/booking-requests/manage/{token}/confirm")
status, _, _ = call(anon, "GET", f"/api/v1/booking-requests/manage/{token}")
assert status["status"] == "confirmed" and status["starts_at"].startswith(slots[1]["starts_at"][:16])
call(anon, "POST", f"/api/v1/booking-requests/manage/{token}/cancel")
call(anon, "POST", f"/api/v1/booking-requests/manage/{token}/cancel", expect=409)
ok("перенос подтверждён клиентом, отмена, повторная отмена — 409")

# --- Администратор -------------------------------------------------------------
items, _, _ = call(admin, "GET", "/api/v1/admin/booking-requests")
assert items[0]["status"] == "cancelled" and items[0]["contact_value"] == CLIENT_EMAIL
call(anon, "GET", "/api/v1/admin/booking-requests", expect=401)
call(admin, "POST", "/api/v1/admin/notifications/test", expect=503)
ok("список заявок администратора с контактом, без входа — 401, Telegram не настроен — 503")

print(f"\n{len(checks)} smoke checks passed")
