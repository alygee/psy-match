from enum import Enum

from sqlalchemy import Boolean, Integer, String
from sqlalchemy import Enum as SqlEnum
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class UserRole(str, Enum):
    ADMIN = "admin"
    PSYCHOLOGIST = "psychologist"


class User(Base):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    email: Mapped[str] = mapped_column(String(320), unique=True, index=True)
    password_hash: Mapped[str] = mapped_column(String(255))
    role: Mapped[UserRole] = mapped_column(SqlEnum(UserRole, native_enum=False, values_callable=lambda items: [item.value for item in items]))
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    requires_password_change: Mapped[bool] = mapped_column(Boolean, default=False)
