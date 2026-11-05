import re
from datetime import datetime
from typing import Literal

from email_validator import EmailNotValidError, validate_email
from pydantic import BaseModel, ConfigDict, Field, model_validator

PHONE_DIGITS = re.compile(r"\D")


def normalize_phone(value: str) -> str:
    if not re.fullmatch(r"[\d\s()+\-]+", value):
        raise ValueError("Укажите телефон в формате +7 900 000-00-00")
    digits = PHONE_DIGITS.sub("", value)
    if len(digits) == 11 and digits[0] in "78":
        digits = digits[1:]
    if len(digits) != 10 or digits[0] not in "3489":
        raise ValueError("Укажите российский номер телефона")
    return f"+7{digits}"


class BookingCreateRequest(BaseModel):
    # extra="forbid": свободный текст о причинах обращения или здоровье не принимается.
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    slot_id: int = Field(ge=1)
    format: Literal["online", "offline"]
    client_name: str = Field(min_length=1, max_length=120)
    contact_type: Literal["phone", "email"]
    contact_value: str = Field(min_length=3, max_length=320)
    # Согласие на обработку ПДн обязательно: без него заявка не принимается.
    personal_data_consent: Literal[True]

    @model_validator(mode="after")
    def validate_contact(self) -> "BookingCreateRequest":
        if self.contact_type == "phone":
            self.contact_value = normalize_phone(self.contact_value)
        else:
            try:
                self.contact_value = validate_email(
                    self.contact_value, check_deliverability=False
                ).normalized
            except EmailNotValidError as exc:
                raise ValueError("Укажите корректный e-mail") from exc
        return self

    def __repr__(self) -> str:  # не выводить персональные данные в логи и трассировки
        return f"BookingCreateRequest(slot_id={self.slot_id}, format={self.format!r})"

    __str__ = __repr__


class BookingCreatedResponse(BaseModel):
    request_id: int
    status: str
    manage_token: str


class BookingSlot(BaseModel):
    id: int
    starts_at: datetime
    ends_at: datetime
    format: str


class BookingStatusResponse(BaseModel):
    """Состояние заявки для страницы клиента: без контактов клиента; адрес и ссылка — после подтверждения."""

    status: str
    psychologist_name: str
    psychologist_slug: str
    format: str
    starts_at: datetime
    ends_at: datetime
    psychologist_deadline_at: datetime | None
    client_deadline_at: datetime | None
    alternative_proposed: bool
    # Раскрываются только после подтверждения записи клиентом.
    exact_address: str | None
    meeting_url: str | None
    pending_slot: BookingSlot | None
    reschedule_initiator: str | None
    reschedule_deadline_at: datetime | None


class PsychologistBookingResponse(BaseModel):
    """Заявка в кабинете психолога. Контакт клиента не отдаётся: связь ведёт администратор."""

    id: int
    status: str
    client_name: str
    format: str
    slot: BookingSlot
    alternative_proposed: bool
    meeting_url: str | None
    psychologist_deadline_at: datetime | None
    client_deadline_at: datetime | None
    pending_slot: BookingSlot | None
    reschedule_initiator: str | None
    reschedule_deadline_at: datetime | None
    created_at: datetime


class ProposeTimeRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    alternative_slot_id: int = Field(ge=1)


class MeetingLinkRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    meeting_url: str = Field(max_length=500)

    @model_validator(mode="after")
    def validate_url(self) -> "MeetingLinkRequest":
        if not re.fullmatch(r"https://[^\s/$.?#][^\s]*", self.meeting_url):
            raise ValueError("Ссылка должна начинаться с https://")
        return self


class RescheduleRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    slot_id: int = Field(ge=1)


class AdminBookingResponse(BaseModel):
    """Заявка для администратора: здесь нужны имя и контакт — он связывается с клиентом вручную."""

    id: int
    status: str
    client_name: str
    contact_type: str
    contact_value: str
    psychologist_name: str
    format: str
    slot: BookingSlot
    pending_slot: BookingSlot | None
    reschedule_initiator: str | None
    psychologist_deadline_at: datetime | None
    client_deadline_at: datetime | None
    reschedule_deadline_at: datetime | None
    created_at: datetime
    notification_failed: bool
