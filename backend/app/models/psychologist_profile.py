from enum import Enum

from sqlalchemy import JSON, ForeignKey, Integer, String, Text
from sqlalchemy import Enum as SqlEnum
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class ProfileStatus(str, Enum):
    DRAFT = "draft"
    PUBLISHED = "published"


class PsychologistProfile(Base):
    __tablename__ = "psychologist_profiles"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), unique=True)
    slug: Mapped[str] = mapped_column(String(100), unique=True, index=True)
    display_name: Mapped[str] = mapped_column(String(160))
    bio: Mapped[str] = mapped_column(Text, default="")
    price_rub: Mapped[int] = mapped_column(Integer)
    formats: Mapped[list[str]] = mapped_column(JSON)
    neighborhood: Mapped[str] = mapped_column(String(160))
    exact_address: Mapped[str] = mapped_column(String(500))
    photo_path: Mapped[str | None] = mapped_column(String(200), nullable=True, default=None)
    video_url: Mapped[str | None] = mapped_column(String(500), nullable=True, default=None)
    status: Mapped[ProfileStatus] = mapped_column(
        SqlEnum(ProfileStatus, native_enum=False, values_callable=lambda items: [item.value for item in items]), default=ProfileStatus.DRAFT
    )
