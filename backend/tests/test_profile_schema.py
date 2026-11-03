import pytest
from pydantic import ValidationError

from app.schemas.profile import PsychologistInviteRequest


def base_invite(**overrides: object) -> dict[str, object]:
    return {
        "email": "anna@example.com",
        "display_name": "Анна Смирнова",
        "slug": "anna-smirnova",
        "price_rub": 3500,
        "formats": ["online"],
        "neighborhood": "Центр",
        "exact_address": "ул. Баумана, 1",
        **overrides,
    }


def test_invite_rejects_invalid_email() -> None:
    with pytest.raises(ValidationError):
        PsychologistInviteRequest(**base_invite(email="not-an-email"))


def test_invite_rejects_unknown_consultation_format() -> None:
    with pytest.raises(ValidationError):
        PsychologistInviteRequest(**base_invite(formats=["phone"]))
