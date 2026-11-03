from collections.abc import Generator

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.exc import OperationalError
from sqlalchemy.orm import Session

from app.config import Settings
from app.db.session import get_db_session
from app.main import create_app
from app.models.user import User


def test_liveness_does_not_touch_database(client: TestClient) -> None:
    response = client.get("/api/v1/health/live")

    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_readiness_checks_database(client: TestClient) -> None:
    response = client.get("/api/v1/health/ready")

    assert response.status_code == 200
    assert response.json() == {"status": "ok", "database": "ok"}


def test_readiness_fails_when_database_is_down() -> None:
    class BrokenSession:
        def execute(self, *_: object) -> None:
            raise OperationalError("SELECT 1", {}, Exception("connection refused to db-host:5432"))

    def broken() -> Generator[BrokenSession, None, None]:
        yield BrokenSession()

    app = create_app(Settings(environment="development"))
    app.dependency_overrides[get_db_session] = broken
    with TestClient(app) as test_client:
        response = test_client.get("/api/v1/health/ready")

    assert response.status_code == 503
    assert response.json() == {"status": "unavailable", "database": "error"}
    assert "db-host" not in response.text


def test_legacy_health_endpoint_still_works(client: TestClient) -> None:
    assert client.get("/api/v1/health").json() == {"status": "ok"}


def production_settings(**overrides: object) -> Settings:
    values: dict[str, object] = {
        "environment": "production",
        "site_url": "https://psy.example.ru",
        "database_url": "postgresql+psycopg://app:strong-password@postgres:5432/app",
    }
    values.update(overrides)
    return Settings(**values)


def test_api_docs_are_disabled_in_production() -> None:
    with TestClient(create_app(production_settings())) as test_client:
        for path in ("/docs", "/redoc", "/openapi.json", "/api/v1/openapi.json"):
            assert test_client.get(path).status_code == 404


def test_api_docs_are_available_in_development() -> None:
    with TestClient(create_app(Settings(environment="development"))) as test_client:
        assert test_client.get("/openapi.json").status_code == 200


@pytest.mark.parametrize(
    ("overrides", "message"),
    [
        ({"site_url": "http://psy.example.ru"}, "SITE_URL"),
        ({"database_url": "postgresql+psycopg://psychology:psychology@postgres:5432/psychology"}, "DATABASE_URL"),
        ({"telegram_bot_token": "123:abc", "telegram_chat_id": ""}, "TELEGRAM"),
    ],
)
def test_production_settings_reject_unsafe_values(overrides: dict[str, object], message: str) -> None:
    with pytest.raises(ValueError, match=message):
        production_settings(**overrides).validate_for_production()


def test_production_settings_accept_safe_values() -> None:
    production_settings().validate_for_production()


def test_session_cookie_is_secure_in_production(
    db_session: Session, admin_user: User, monkeypatch: pytest.MonkeyPatch
) -> None:
    settings = production_settings()
    monkeypatch.setattr("app.api.routes.auth.get_settings", lambda: settings)

    def override() -> Generator[Session, None, None]:
        yield db_session

    app = create_app(settings)
    app.dependency_overrides[get_db_session] = override
    with TestClient(app, base_url="https://testserver") as test_client:
        response = test_client.post(
            "/api/v1/auth/login", json={"email": admin_user.email, "password": "correct-password"}
        )

    cookie = response.headers["set-cookie"].lower()
    assert "secure" in cookie and "httponly" in cookie and "samesite=lax" in cookie
