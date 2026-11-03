from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    database_url: str = "postgresql+psycopg://psychology:psychology@localhost:5432/psychology"
    environment: str = "development"
    site_url: str = "http://localhost:3000"
    # Секреты Telegram задаются только через окружение.
    telegram_bot_token: str = ""
    telegram_chat_id: str = ""

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")


@lru_cache
def get_settings() -> Settings:
    return Settings()
