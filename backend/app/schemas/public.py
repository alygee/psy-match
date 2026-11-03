from datetime import datetime

from pydantic import BaseModel, ConfigDict


class PublicSlot(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    starts_at: datetime
    ends_at: datetime
    format: str


class PublicPsychologistSummary(BaseModel):
    """Публичные поля профиля. Точный адрес и контакты сюда не попадают."""

    slug: str
    display_name: str
    bio: str
    price_rub: int
    formats: list[str]
    neighborhood: str
    photo_url: str | None = None
    video_embed_url: str | None = None
    next_available_at: datetime | None


class PublicPsychologistProfile(PublicPsychologistSummary):
    slots: list[PublicSlot]
