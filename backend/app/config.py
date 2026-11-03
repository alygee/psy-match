from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict

DEFAULT_DB_PASSWORD = "psychology"


class Settings(BaseSettings):
    database_url: str = "postgresql+psycopg://psychology:psychology@localhost:5432/psychology"
    environment: str = "development"
    site_url: str = "http://localhost:3000"
    # Каталог загруженных фото; на production — отдельный volume.
    media_dir: str = "media"
    # Секреты Telegram задаются только через окружение.
    telegram_bot_token: str = ""
    telegram_chat_id: str = ""

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    @property
    def is_production(self) -> bool:
        return self.environment == "production"

    def validate_for_production(self) -> None:
        """Не даёт запустить production с небезопасными значениями по умолчанию."""
        if not self.site_url.startswith("https://"):
            raise ValueError("SITE_URL must use https:// in production")
        if f":{DEFAULT_DB_PASSWORD}@" in self.database_url or self.database_url.startswith("sqlite"):
            raise ValueError("DATABASE_URL must use PostgreSQL with a non-default password in production")
        if bool(self.telegram_bot_token) != bool(self.telegram_chat_id):
            raise ValueError("TELEGRAM_BOT_TOKEN and TELEGRAM_CHAT_ID must be set together")


@lru_cache
def get_settings() -> Settings:
    return Settings()
