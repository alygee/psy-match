from fastapi import FastAPI

from app.api.routes import admin, auth, booking, health, media, psychologist, public
from app.config import Settings, get_settings


def create_app(settings: Settings | None = None) -> FastAPI:
    settings = settings or get_settings()
    if settings.is_production:
        settings.validate_for_production()
    # На production схема API и Swagger не публикуются.
    docs = {} if not settings.is_production else {"docs_url": None, "redoc_url": None, "openapi_url": None}
    application = FastAPI(title="Psychology Platform API", version="0.1.0", **docs)
    for router in (health.router, auth.router, admin.router, public.router, psychologist.router, booking.router, media.router):
        application.include_router(router, prefix="/api/v1")
    return application


app = create_app()
