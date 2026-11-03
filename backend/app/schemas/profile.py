from typing import Literal

from pydantic import (
    BaseModel,
    ConfigDict,
    EmailStr,
    Field,
    computed_field,
    field_validator,
)

from app.services.media import photo_url as build_photo_url
from app.services.video import to_embed_url


class PsychologistInviteRequest(BaseModel):
    email: EmailStr
    display_name: str = Field(min_length=1, max_length=160)
    slug: str = Field(min_length=1, max_length=100, pattern=r"^[a-z0-9]+(?:-[a-z0-9]+)*$")
    price_rub: int = Field(gt=0)
    formats: list[Literal["online", "offline"]] = Field(min_length=1)
    neighborhood: str = Field(min_length=1, max_length=160)
    exact_address: str = Field(min_length=1, max_length=500)


class ProfileUpdateRequest(BaseModel):
    display_name: str | None = Field(default=None, min_length=1, max_length=160)
    slug: str | None = Field(default=None, min_length=1, max_length=100, pattern=r"^[a-z0-9]+(?:-[a-z0-9]+)*$")
    bio: str | None = None
    price_rub: int | None = Field(default=None, gt=0)
    formats: list[Literal["online", "offline"]] | None = None
    neighborhood: str | None = Field(default=None, min_length=1, max_length=160)
    exact_address: str | None = Field(default=None, min_length=1, max_length=500)
    video_url: str | None = Field(default=None, max_length=500)

    @field_validator("video_url")
    @classmethod
    def validate_video_url(cls, value: str | None) -> str | None:
        if value is None or not value.strip():
            return None
        if to_embed_url(value) is None:
            raise ValueError("Поддерживаются ссылки на YouTube, RuTube и VK Видео")
        return value.strip()


class ProfileResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    user_id: int
    slug: str
    display_name: str
    bio: str
    price_rub: int
    formats: list[str]
    neighborhood: str
    exact_address: str
    status: str
    photo_path: str | None = Field(default=None, exclude=True)
    video_url: str | None = None

    @computed_field
    @property
    def photo_url(self) -> str | None:
        return build_photo_url(self.photo_path)
